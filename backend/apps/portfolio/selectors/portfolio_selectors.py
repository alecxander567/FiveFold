"""Portfolio query composition for internal and public endpoints."""

from django.db.models import Q, QuerySet, TextField
from django.db.models.functions import Cast

from apps.accounts.models import User
from apps.portfolio.models import MemberShowcase, ProjectShowcase, ShowcaseStatus

PROJECT_SHOWCASE_ORDERING_FIELDS = {
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "published_at",
    "-published_at",
    "status",
    "-status",
    "public_title",
    "-public_title",
}
MEMBER_SHOWCASE_ORDERING_FIELDS = {
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "published_at",
    "-published_at",
    "status",
    "-status",
    "public_name",
    "-public_name",
}
TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)


def get_project_showcases_queryset(
    *,
    user: User,
    status: str | None = None,
    search: str | None = None,
    ordering: str | None = None,
) -> QuerySet[ProjectShowcase]:
    queryset = ProjectShowcase.objects.select_related(
        "project",
        "project__project_lead",
        "submitted_by",
        "reviewed_by",
        "client_consent_recorded_by",
    )
    if user.role not in TEAM_ADMIN_ROLES:
        queryset = queryset.filter(project__project_lead=user)
    if status:
        queryset = queryset.filter(status=status)
    if search:
        queryset = queryset.filter(
            Q(public_title__icontains=search)
            | Q(public_summary__icontains=search)
            | Q(project__name__icontains=search)
        )
    if ordering and ordering in PROJECT_SHOWCASE_ORDERING_FIELDS:
        return queryset.order_by(ordering)
    return queryset.order_by("-created_at")


def get_member_showcases_queryset(
    *,
    user: User,
    status: str | None = None,
    search: str | None = None,
    ordering: str | None = None,
) -> QuerySet[MemberShowcase]:
    queryset = MemberShowcase.objects.select_related(
        "user",
        "submitted_by",
        "reviewed_by",
    )
    if user.role not in TEAM_ADMIN_ROLES:
        queryset = queryset.filter(user=user)
    if status:
        queryset = queryset.filter(status=status)
    if search:
        queryset = queryset.filter(
            Q(public_name__icontains=search)
            | Q(public_title__icontains=search)
            | Q(public_bio__icontains=search)
        )
    if ordering and ordering in MEMBER_SHOWCASE_ORDERING_FIELDS:
        return queryset.order_by(ordering)
    return queryset.order_by("-created_at")


def get_published_project_showcases_queryset(
    *,
    search: str | None = None,
    tag: str | None = None,
) -> QuerySet[ProjectShowcase]:
    """Published project showcases only. Public serializers use an allowlist."""
    queryset = ProjectShowcase.objects.filter(status=ShowcaseStatus.PUBLISHED)
    if search:
        queryset = queryset.filter(
            Q(public_title__icontains=search)
            | Q(public_summary__icontains=search)
            | Q(challenge__icontains=search)
            | Q(solution__icontains=search)
        )
    clean_tag = (tag or "").strip()
    if clean_tag:
        queryset = queryset.annotate(tags_text=Cast("technology_tags", TextField())).filter(
            tags_text__icontains=f'"{clean_tag}"'
        )
    return queryset.order_by("-published_at", "-created_at")


def get_published_member_showcases_queryset(
    *,
    search: str | None = None,
) -> QuerySet[MemberShowcase]:
    """Published member showcases only. Public serializers use an allowlist."""
    queryset = MemberShowcase.objects.filter(status=ShowcaseStatus.PUBLISHED)
    if search:
        queryset = queryset.filter(
            Q(public_name__icontains=search)
            | Q(public_title__icontains=search)
            | Q(public_bio__icontains=search)
        )
    return queryset.order_by("-published_at", "-created_at")
