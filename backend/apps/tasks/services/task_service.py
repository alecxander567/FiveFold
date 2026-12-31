"""Task services: creation, updates, assignment, status, and deletion."""

import uuid
from datetime import date
from typing import Any

from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import MemberProfile, User
from apps.notifications.services.notification_service import notify_user
from apps.projects.models import Project, ProjectMember
from apps.projects.services.activity_service import record_project_activity
from apps.projects.services.project_service import assert_can_manage_project
from apps.tasks.models import Task
from apps.tasks.selectors.task_selectors import get_task_detail_queryset, get_tasks_queryset
from common.exceptions import DomainError, NotFoundError, PermissionDeniedError

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)
TASK_CREATE_STATUSES = (Task.Status.BACKLOG, Task.Status.TODO)
MAX_TASK_LIST_ITEMS = 50
TASK_WRITABLE_FIELDS = {
    "title",
    "description",
    "priority",
    "start_date",
    "due_date",
    "position",
    "assignee",
}
COMPLETION_ONLY_STATUSES = (Task.Status.IN_REVIEW, Task.Status.DONE)
TASK_STATUS_TRANSITIONS: dict[str, set[str]] = {
    Task.Status.BACKLOG: {Task.Status.TODO, Task.Status.CANCELLED},
    Task.Status.TODO: {Task.Status.IN_PROGRESS, Task.Status.CANCELLED},
    Task.Status.IN_PROGRESS: {Task.Status.BLOCKED, Task.Status.CANCELLED},
    Task.Status.BLOCKED: {Task.Status.IN_PROGRESS, Task.Status.CANCELLED},
    Task.Status.IN_REVIEW: set(),
    Task.Status.DONE: set(),
    Task.Status.CANCELLED: set(),
}


def _assert_team_admin(actor: User, message: str) -> None:
    if actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(message)


def _user_is_approved_member(user: User | None) -> bool:
    if not user or not user.is_active:
        return False
    if user.role == User.Role.ADMIN:
        return True
    profile = getattr(user, "profile", None)
    return profile is not None and profile.approval_status == MemberProfile.ApprovalStatus.APPROVED


def _assert_assignable_user(user: User | None, project: Project) -> None:
    if user is None:
        return
    if not _user_is_approved_member(user):
        raise DomainError("Task assignee must be an active approved team member.")
    if not _can_access_project(user, project):
        raise DomainError("Task assignee must have access to this project.")


def _project_allows_task_changes(project: Project) -> None:
    if project.status in (Project.Status.ARCHIVED, Project.Status.CANCELLED):
        raise DomainError("Tasks cannot be changed on an archived or cancelled project.")


def _can_access_project(actor: User, project: Project) -> bool:
    if actor.role in TEAM_ADMIN_ROLES:
        return True
    if project.project_lead_id == actor.id:
        return True
    return ProjectMember.objects.filter(
        project_id=project.id,
        user=actor,
        left_at__isnull=True,
    ).exists()


def can_view_task(actor: User, task: Task) -> bool:
    return _can_access_project(actor, task.project)


def assert_can_view_task(actor: User, task: Task) -> None:
    if not can_view_task(actor, task):
        raise PermissionDeniedError("You do not have access to this task.")


def can_manage_task(actor: User, task: Task) -> bool:
    if actor.role in TEAM_ADMIN_ROLES:
        return True
    return task.project.project_lead_id == actor.id


def assert_can_manage_task(actor: User, task: Task) -> None:
    if not can_manage_task(actor, task):
        raise PermissionDeniedError(
            "Only an Administrator, Co-Administrator, or the project lead can manage this task."
        )


def get_task(task_id: object) -> Task:
    task = get_task_detail_queryset().filter(pk=task_id).first()
    if task is None:
        raise NotFoundError("Task not found.")
    return task


def _validate_dates(start_date: date | None, due_date: date | None) -> None:
    if start_date and due_date and due_date < start_date:
        raise DomainError("The due date must not be before the start date.")


def _clean_title(value: Any) -> str:
    title = (value or "").strip()
    if not title:
        raise DomainError("Task title is required.")
    return title[:200]


def _notify_assignee(
    *,
    task: Task,
    assignee: User,
    event_type: str,
    template_key: str,
    request: HttpRequest | None = None,
) -> None:
    project = task.project
    action = "reassigned to" if event_type == "task.reassigned" else "assigned to"
    notify_user(
        recipient=assignee,
        event_type=event_type,
        title=f"Task {action} you: {task.title}",
        body=f"You were {action} task {task.title} in project {project.name}.",
        target_type="task",
        target_id=str(task.id),
        email_template_key=template_key,
        email_context={
            "task_title": task.title,
            "project_name": project.name,
            "due_date": task.due_date.isoformat() if task.due_date else "",
        },
        email_event_key=f"{event_type}:{task.id}:{assignee.id}:{uuid.uuid4().hex}",
    )


def create_task(
    *,
    actor: User,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> Task:
    project = data.get("project")
    if project is None:
        raise DomainError("A project is required.")
    assert_can_manage_project(actor, project)
    _project_allows_task_changes(project)

    payload = {key: value for key, value in data.items() if key in TASK_WRITABLE_FIELDS}
    payload["title"] = _clean_title(payload.get("title"))
    status_value = data.get("status") or Task.Status.TODO
    if status_value not in Task.Status.values:
        raise DomainError("Invalid task status.")
    if status_value not in TASK_CREATE_STATUSES:
        raise DomainError("New tasks must start in Backlog or To Do status.")
    priority_value = payload.get("priority") or Task.Priority.MEDIUM
    if priority_value not in Task.Priority.values:
        raise DomainError("Invalid task priority.")
    payload["priority"] = priority_value
    position = payload.get("position")
    if position is None:
        payload["position"] = 0
    elif position < 0:
        raise DomainError("Position must not be negative.")
    _validate_dates(payload.get("start_date"), payload.get("due_date"))
    assignee = payload.get("assignee")
    _assert_assignable_user(assignee, project)

    with transaction.atomic():
        task = Task.objects.create(
            project=project,
            status=status_value,
            created_by=actor,
            **payload,
        )
        record_project_activity(
            project=project,
            actor=actor,
            action="task.created",
            summary=f"Task {task.title} created.",
            metadata={"task_id": str(task.id), "status": task.status},
            request=request,
        )
        if assignee is not None:
            record_project_activity(
                project=project,
                actor=actor,
                action="task.assigned",
                summary=f"Task {task.title} assigned to {assignee.email}.",
                metadata={"task_id": str(task.id), "assignee_id": str(assignee.id)},
                request=request,
            )
            _notify_assignee(
                task=task,
                assignee=assignee,
                event_type="task.assigned",
                template_key="task_assigned",
                request=request,
            )
    return get_task(task.id)


def create_task_list(
    *,
    actor: User,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> list[Task]:
    """Create a checklist of tasks for one project and optional assignee.

    One in-app notification and one email go to the assignee for the whole
    list so a checklist does not fan out one message per item.
    """
    project = data.get("project")
    if project is None:
        raise DomainError("A project is required.")
    assert_can_manage_project(actor, project)
    _project_allows_task_changes(project)

    items = data.get("items") or []
    if not items:
        raise DomainError("Add at least one task to the list.")
    if len(items) > MAX_TASK_LIST_ITEMS:
        raise DomainError(f"A task list can contain at most {MAX_TASK_LIST_ITEMS} tasks.")
    status_value = data.get("status") or Task.Status.TODO
    if status_value not in Task.Status.values:
        raise DomainError("Invalid task status.")
    if status_value not in TASK_CREATE_STATUSES:
        raise DomainError("New tasks must start in Backlog or To Do status.")
    priority_value = data.get("priority") or Task.Priority.MEDIUM
    if priority_value not in Task.Priority.values:
        raise DomainError("Invalid task priority.")
    start_date = data.get("start_date")
    shared_due_date = data.get("due_date")
    _validate_dates(start_date, shared_due_date)
    assignee = data.get("assignee")
    _assert_assignable_user(assignee, project)

    cleaned_items: list[dict[str, Any]] = []
    for item in items:
        title = _clean_title(item.get("title"))
        description = (item.get("description") or "").strip()
        due_date = item.get("due_date") or shared_due_date
        _validate_dates(start_date, due_date)
        cleaned_items.append({"title": title, "description": description, "due_date": due_date})

    with transaction.atomic():
        tasks: list[Task] = []
        for index, item in enumerate(cleaned_items):
            task = Task.objects.create(
                project=project,
                title=item["title"],
                description=item["description"],
                status=status_value,
                priority=priority_value,
                assignee=assignee,
                start_date=start_date,
                due_date=item["due_date"],
                position=index,
                created_by=actor,
            )
            tasks.append(task)
            record_project_activity(
                project=project,
                actor=actor,
                action="task.created",
                summary=f"Task {task.title} created.",
                metadata={
                    "task_id": str(task.id),
                    "status": task.status,
                    "task_list": True,
                },
                request=request,
            )
        if assignee is not None:
            titles = [task.title for task in tasks]
            label = "1 task" if len(tasks) == 1 else f"{len(tasks)} tasks"
            record_project_activity(
                project=project,
                actor=actor,
                action="task.assigned",
                summary=f"{label} assigned to {assignee.email}.",
                metadata={
                    "task_ids": [str(task.id) for task in tasks],
                    "assignee_id": str(assignee.id),
                    "task_list": True,
                },
                request=request,
            )
            notify_user(
                recipient=assignee,
                event_type="task.assigned",
                title=f"{label} assigned to you in {project.name}",
                body="You were assigned: " + ", ".join(titles),
                target_type="project",
                target_id=str(project.id),
                email_template_key="task_list_assigned",
                email_context={
                    "project_name": project.name,
                    "task_titles": titles,
                    "task_count": len(tasks),
                    "due_date": shared_due_date.isoformat() if shared_due_date else "",
                },
                email_event_key=(
                    f"task.assigned:list:{project.id}:{assignee.id}:{uuid.uuid4().hex}"
                ),
            )
    return [get_task(task.id) for task in tasks]


def get_unseen_assigned_task_count(*, user: User) -> int:
    """Count active tasks assigned to the user that were never opened."""
    return (
        get_tasks_queryset(user=user)
        .filter(assignee=user, assignee_seen_at__isnull=True)
        .exclude(status__in=[Task.Status.DONE, Task.Status.CANCELLED])
        .count()
    )


def mark_assigned_tasks_seen(*, user: User) -> int:
    """Mark the user's unseen assigned tasks as seen once the to-do list is opened."""
    return (
        get_tasks_queryset(user=user)
        .filter(assignee=user, assignee_seen_at__isnull=True)
        .exclude(status__in=[Task.Status.DONE, Task.Status.CANCELLED])
        .update(assignee_seen_at=timezone.now())
    )


def update_task(
    *,
    actor: User,
    task_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> Task:
    task = get_task(task_id)
    assert_can_manage_task(actor, task)
    _project_allows_task_changes(task.project)

    cleaned = {key: value for key, value in data.items() if key in TASK_WRITABLE_FIELDS}
    if "title" in cleaned:
        cleaned["title"] = _clean_title(cleaned["title"])
    if "priority" in cleaned and cleaned["priority"] not in Task.Priority.values:
        raise DomainError("Invalid task priority.")
    if "position" in cleaned and cleaned["position"] is not None and cleaned["position"] < 0:
        raise DomainError("Position must not be negative.")
    _validate_dates(
        cleaned.get("start_date", task.start_date),
        cleaned.get("due_date", task.due_date),
    )

    changed: dict[str, Any] = {}
    for field, value in cleaned.items():
        if field == "assignee":
            new_id = value.id if value is not None else None
            if task.assignee_id != new_id:
                changed[field] = value
        elif getattr(task, field) != value:
            changed[field] = value
    if not changed:
        return task

    previous_assignee_id = task.assignee_id
    new_assignee = changed.get("assignee")
    _assert_assignable_user(new_assignee, task.project)
    with transaction.atomic():
        update_fields = list(changed.keys())
        for field, value in changed.items():
            if field == "assignee":
                task.assignee = value
                task.assignee_seen_at = None
                update_fields.append("assignee_seen_at")
            else:
                setattr(task, field, value)
        task.save(update_fields=[*update_fields, "updated_at"])
        record_project_activity(
            project=task.project,
            actor=actor,
            action="task.updated",
            summary=f"Task {task.title} updated.",
            metadata={"task_id": str(task.id), "changed_fields": sorted(changed.keys())},
            request=request,
        )
        if "assignee" in changed and new_assignee is not None:
            assignment_action = (
                "task.reassigned" if previous_assignee_id is not None else "task.assigned"
            )
            record_project_activity(
                project=task.project,
                actor=actor,
                action=assignment_action,
                summary=f"Task {task.title} assigned to {new_assignee.email}.",
                metadata={
                    "task_id": str(task.id),
                    "before_assignee_id": str(previous_assignee_id or ""),
                    "after_assignee_id": str(new_assignee.id),
                },
                request=request,
            )
            _notify_assignee(
                task=task,
                assignee=new_assignee,
                event_type="task.reassigned" if previous_assignee_id else "task.assigned",
                template_key="task_reassigned" if previous_assignee_id else "task_assigned",
                request=request,
            )
    return get_task(task.id)


def assign_task(
    *,
    actor: User,
    task_id: object,
    user: User,
    request: HttpRequest | None = None,
) -> Task:
    return update_task(
        actor=actor,
        task_id=task_id,
        data={"assignee": user},
        request=request,
    )


def transition_task_status(
    *,
    actor: User,
    task_id: object,
    new_status: str,
    request: HttpRequest | None = None,
) -> Task:
    task = get_task(task_id)
    assert_can_view_task(actor, task)
    manager = can_manage_task(actor, task)
    if not manager and task.assignee_id != actor.id:
        raise PermissionDeniedError("Only the assignee or a task manager can change task status.")
    _project_allows_task_changes(task.project)
    if new_status not in Task.Status.values:
        raise DomainError("Invalid task status.")
    if new_status == task.status:
        return task
    if new_status in COMPLETION_ONLY_STATUSES:
        raise DomainError(
            "In Review is set by submitting completion documentation, and Done is set by "
            "an Administrator or Co-Administrator approval."
        )
    if new_status == Task.Status.CANCELLED and not manager:
        raise PermissionDeniedError("Only a task manager can cancel a task.")
    allowed = TASK_STATUS_TRANSITIONS.get(task.status, set())
    if new_status not in allowed:
        raise DomainError(f"Cannot change task status from '{task.status}' to '{new_status}'.")
    with transaction.atomic():
        previous = task.status
        task.status = new_status
        task.save(update_fields=["status", "updated_at"])
        record_project_activity(
            project=task.project,
            actor=actor,
            action="task.status_changed",
            summary=f"Task {task.title} status changed from {previous} to {new_status}.",
            metadata={"task_id": str(task.id), "before": previous, "after": new_status},
            request=request,
        )
    return get_task(task.id)


def delete_task(
    *,
    actor: User,
    task_id: object,
    request: HttpRequest | None = None,
) -> None:
    task = get_task(task_id)
    assert_can_manage_task(actor, task)
    _project_allows_task_changes(task.project)
    with transaction.atomic():
        task_id_value = str(task.id)
        title = task.title
        project = task.project
        task.delete()
        record_project_activity(
            project=project,
            actor=actor,
            action="task.deleted",
            summary=f"Task {title} deleted.",
            metadata={"task_id": task_id_value},
            request=request,
        )
