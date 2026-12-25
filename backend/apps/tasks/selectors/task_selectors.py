"""Task query composition with per-user visibility scoping."""

import uuid

from django.db.models import Q, QuerySet

from apps.accounts.models import User
from apps.tasks.models import Task, TaskComment, TaskCompletion

TASK_ORDERING_FIELDS = {
    "title",
    "-title",
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "due_date",
    "-due_date",
    "start_date",
    "-start_date",
    "priority",
    "-priority",
    "status",
    "-status",
    "position",
    "-position",
}
DEFAULT_ORDERING = ("position", "due_date", "created_at")


def _visible_tasks_filter(user: User) -> Q:
    if user.role in (User.Role.ADMIN, User.Role.CO_ADMIN):
        return Q()
    return (
        Q(project__project_lead=user)
        | Q(project__members__user=user, project__members__left_at__isnull=True)
        | Q(assignee=user)
    )


def _valid_uuid(value: object) -> bool:
    try:
        uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return False
    return True


def get_tasks_queryset(
    *,
    user: User,
    project_id: object | None = None,
    status: str | None = None,
    priority: str | None = None,
    assignee_id: object | None = None,
    search: str | None = None,
    ordering: str | None = None,
) -> QuerySet[Task]:
    """Tasks the user may see.

    Administrators and Co-Administrators see every task. Other members see
    tasks in projects they lead or belong to, plus tasks assigned to them.
    """
    queryset = Task.objects.select_related(
        "project",
        "assignee",
        "created_by",
    ).filter(_visible_tasks_filter(user))
    if project_id:
        if not _valid_uuid(project_id):
            return queryset.none()
        queryset = queryset.filter(project_id=project_id)
    if status:
        queryset = queryset.filter(status=status)
    if priority:
        queryset = queryset.filter(priority=priority)
    if assignee_id:
        if not _valid_uuid(assignee_id):
            return queryset.none()
        queryset = queryset.filter(assignee_id=assignee_id)
    if search:
        queryset = queryset.filter(
            Q(title__icontains=search)
            | Q(description__icontains=search)
            | Q(project__name__icontains=search)
        )
    queryset = queryset.distinct()
    if ordering and ordering in TASK_ORDERING_FIELDS:
        return queryset.order_by(ordering)
    return queryset.order_by(*DEFAULT_ORDERING)


def get_task_detail_queryset() -> QuerySet[Task]:
    return Task.objects.select_related(
        "project",
        "project__project_lead",
        "assignee",
        "created_by",
    ).prefetch_related(
        "comments__author",
        "completions__submitted_by",
        "completions__reviewed_by",
    )


def get_task_completions_queryset(*, task_id: object) -> QuerySet[TaskCompletion]:
    return (
        TaskCompletion.objects.select_related("submitted_by", "reviewed_by")
        .filter(task_id=task_id)
        .order_by("-created_at")
    )


def get_task_comments_queryset(*, task_id: object) -> QuerySet[TaskComment]:
    return (
        TaskComment.objects.select_related("author").filter(task_id=task_id).order_by("created_at")
    )
