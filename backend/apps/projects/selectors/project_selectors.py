"""Project query composition with per-user visibility scoping."""

from django.db.models import Q, QuerySet

from apps.accounts.models import User
from apps.projects.models import Milestone, Project, ProjectActivity, ProjectMember

PROJECT_ORDERING_FIELDS = {
    "name",
    "-name",
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "status",
    "-status",
    "priority",
    "-priority",
    "target_end_date",
    "-target_end_date",
}
DEFAULT_ORDERING = "-created_at"


def _visible_project_ids_filter(user: User) -> Q:
    if user.role in (User.Role.ADMIN, User.Role.CO_ADMIN):
        return Q()
    return Q(members__user=user, members__left_at__isnull=True) | Q(project_lead=user)


def get_projects_queryset(
    *,
    user: User,
    status: str | None = None,
    priority: str | None = None,
    client_id: object | None = None,
    search: str | None = None,
    ordering: str | None = None,
) -> QuerySet[Project]:
    """Projects the user may see.

    Administrators and Co-Administrators see every project. Other members see
    only projects they lead or belong to.
    """
    queryset = Project.objects.select_related(
        "client",
        "project_lead",
        "created_by",
    ).filter(_visible_project_ids_filter(user))
    if status:
        queryset = queryset.filter(status=status)
    if priority:
        queryset = queryset.filter(priority=priority)
    if client_id:
        queryset = queryset.filter(client_id=client_id)
    if search:
        queryset = queryset.filter(
            Q(name__icontains=search)
            | Q(summary__icontains=search)
            | Q(client__name__icontains=search)
            | Q(client__organization_name__icontains=search)
        )
    field = ordering if ordering in PROJECT_ORDERING_FIELDS else DEFAULT_ORDERING
    return queryset.distinct().order_by(field)


def get_project_detail_queryset() -> QuerySet[Project]:
    return Project.objects.select_related(
        "client",
        "project_lead",
        "created_by",
        "source_submission",
    ).prefetch_related("members__user", "milestones")


def get_project_members_queryset(*, project_id: object) -> QuerySet[ProjectMember]:
    return ProjectMember.objects.select_related("user").filter(project_id=project_id)


def get_milestones_queryset(*, project_id: object) -> QuerySet[Milestone]:
    return Milestone.objects.filter(project_id=project_id).order_by(
        "position", "due_date", "created_at"
    )


def get_project_activity_queryset(*, project_id: object) -> QuerySet[ProjectActivity]:
    return (
        ProjectActivity.objects.select_related("actor")
        .filter(project_id=project_id)
        .order_by("-created_at")
    )
