"""Task completion submission and review services."""

from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import User
from apps.notifications.services.notification_service import notify_user
from apps.projects.services.activity_service import record_project_activity
from apps.tasks.models import Task, TaskCompletion
from apps.tasks.selectors.task_selectors import get_task_detail_queryset
from common.exceptions import ConflictError, DomainError, NotFoundError, PermissionDeniedError

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)
MAX_DOCUMENTATION_LENGTH = 20000
SUBMITTABLE_STATUSES = (
    Task.Status.BACKLOG,
    Task.Status.TODO,
    Task.Status.IN_PROGRESS,
    Task.Status.BLOCKED,
)


def _assert_reviewer(actor: User) -> None:
    if actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(
            "Only an Administrator or Co-Administrator can review completion documentation."
        )


def get_task(task_id: object) -> Task:
    task = get_task_detail_queryset().filter(pk=task_id).first()
    if task is None:
        raise NotFoundError("Task not found.")
    return task


def _notify_submitter(
    *,
    task: Task,
    completion: TaskCompletion,
    approved: bool,
) -> None:
    submitter = completion.submitted_by
    if submitter is None:
        return
    if approved:
        event_type = "task.completion_approved"
        template_key = "task_completion_approved"
        title = f"Task completion approved: {task.title}"
        body = f"Your completion documentation for {task.title} was approved."
    else:
        event_type = "task.completion_declined"
        template_key = "task_completion_declined"
        title = f"Task completion declined: {task.title}"
        body = (
            f"Your completion documentation for {task.title} was declined. "
            "Open the task to read the review notes."
        )
    notify_user(
        recipient=submitter,
        event_type=event_type,
        title=title,
        body=body,
        target_type="task",
        target_id=str(task.id),
        email_template_key=template_key,
        email_context={
            "task_title": task.title,
            "project_name": task.project.name,
            "review_notes": completion.review_notes,
        },
        email_event_key=f"{event_type}:{completion.id}:{submitter.id}",
    )


def submit_task_completion(
    *,
    actor: User,
    task_id: object,
    documentation: str,
    request: HttpRequest | None = None,
) -> TaskCompletion:
    """Store completion proof and move the task to In Review.

    Runs under a lock on the task row so only one pending completion exists.
    """
    with transaction.atomic():
        task = (
            Task.objects.select_for_update(of=("self",))
            .select_related("project", "assignee")
            .filter(pk=task_id)
            .first()
        )
        if task is None:
            raise NotFoundError("Task not found.")
        from apps.tasks.services.task_service import assert_can_view_task

        assert_can_view_task(actor, task)
        if task.assignee_id is None or actor.id != task.assignee_id:
            raise PermissionDeniedError(
                "Only the assigned member can submit completion documentation."
            )
        if task.status == Task.Status.IN_REVIEW:
            raise ConflictError("This task already has a completion review in progress.")
        if task.status not in SUBMITTABLE_STATUSES:
            raise DomainError(
                f"Completion documentation cannot be submitted while the task is '{task.status}'."
            )
        if task.project.status in ("archived", "cancelled"):
            raise DomainError("Tasks cannot be changed on an archived or cancelled project.")
        text = (documentation or "").strip()
        if not text:
            raise DomainError("Completion documentation is required.")
        if len(text) > MAX_DOCUMENTATION_LENGTH:
            raise DomainError("Completion documentation is too long.")
        if TaskCompletion.objects.filter(task=task, status=TaskCompletion.Status.PENDING).exists():
            raise ConflictError("This task already has a completion review in progress.")

        completion = TaskCompletion.objects.create(
            task=task,
            submitted_by=actor,
            documentation=text,
            status=TaskCompletion.Status.PENDING,
        )
        previous = task.status
        task.status = Task.Status.IN_REVIEW
        task.save(update_fields=["status", "updated_at"])
        record_project_activity(
            project=task.project,
            actor=actor,
            action="task.completion_submitted",
            summary=f"Completion submitted for task {task.title}.",
            metadata={
                "task_id": str(task.id),
                "completion_id": str(completion.id),
                "before": previous,
                "after": task.status,
            },
            request=request,
        )
    return completion


def _load_pending_completion(task_id: object, completion_id: object) -> tuple[Task, TaskCompletion]:
    task = (
        Task.objects.select_for_update(of=("self",))
        .select_related("project", "assignee")
        .filter(pk=task_id)
        .first()
    )
    if task is None:
        raise NotFoundError("Task not found.")
    completion = (
        TaskCompletion.objects.select_for_update(of=("self",))
        .select_related("submitted_by")
        .filter(pk=completion_id, task=task)
        .first()
    )
    if completion is None:
        raise NotFoundError("Task completion not found.")
    return task, completion


def approve_task_completion(
    *,
    actor: User,
    task_id: object,
    completion_id: object,
    request: HttpRequest | None = None,
) -> TaskCompletion:
    _assert_reviewer(actor)
    with transaction.atomic():
        task, completion = _load_pending_completion(task_id, completion_id)
        if task.status != Task.Status.IN_REVIEW:
            raise DomainError("Only tasks in review can have completion approved.")
        if completion.status != TaskCompletion.Status.PENDING:
            raise DomainError("This completion submission has already been reviewed.")
        now = timezone.now()
        completion.status = TaskCompletion.Status.APPROVED
        completion.reviewed_by = actor
        completion.reviewed_at = now
        completion.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
        task.status = Task.Status.DONE
        task.completed_at = now
        task.save(update_fields=["status", "completed_at", "updated_at"])
        record_project_activity(
            project=task.project,
            actor=actor,
            action="task.completion_approved",
            summary=f"Completion approved for task {task.title}.",
            metadata={
                "task_id": str(task.id),
                "completion_id": str(completion.id),
                "after": task.status,
            },
            request=request,
        )
        _notify_submitter(task=task, completion=completion, approved=True)
    return completion


def decline_task_completion(
    *,
    actor: User,
    task_id: object,
    completion_id: object,
    review_notes: str,
    request: HttpRequest | None = None,
) -> TaskCompletion:
    _assert_reviewer(actor)
    notes = (review_notes or "").strip()
    if not notes:
        raise DomainError("Review notes are required when declining completion documentation.")
    with transaction.atomic():
        task, completion = _load_pending_completion(task_id, completion_id)
        if task.status != Task.Status.IN_REVIEW:
            raise DomainError("Only tasks in review can have completion declined.")
        if completion.status != TaskCompletion.Status.PENDING:
            raise DomainError("This completion submission has already been reviewed.")
        completion.status = TaskCompletion.Status.DECLINED
        completion.review_notes = notes
        completion.reviewed_by = actor
        completion.reviewed_at = timezone.now()
        completion.save(
            update_fields=["status", "review_notes", "reviewed_by", "reviewed_at", "updated_at"]
        )
        task.status = Task.Status.IN_PROGRESS
        task.completed_at = None
        task.save(update_fields=["status", "completed_at", "updated_at"])
        record_project_activity(
            project=task.project,
            actor=actor,
            action="task.completion_declined",
            summary=f"Completion declined for task {task.title}.",
            metadata={
                "task_id": str(task.id),
                "completion_id": str(completion.id),
                "after": task.status,
            },
            request=request,
        )
        _notify_submitter(task=task, completion=completion, approved=False)
    return completion
