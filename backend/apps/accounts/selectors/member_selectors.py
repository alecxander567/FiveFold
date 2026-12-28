"""Member and join-request query composition."""

from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.accounts.models import Invitation, MemberProfile, MemberRequest, User

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)


def get_members_queryset(
    *,
    viewer: User,
    approval_status: str | None = None,
    role: str | None = None,
    search: str | None = None,
) -> QuerySet[User]:
    queryset = User.objects.select_related("profile").order_by("email")
    if viewer.role in TEAM_ADMIN_ROLES:
        if approval_status:
            queryset = queryset.filter(profile__approval_status=approval_status)
            # Administrators are approved by definition and never need review.
            if approval_status == MemberProfile.ApprovalStatus.PENDING:
                queryset = queryset.exclude(role=User.Role.ADMIN)
    else:
        queryset = queryset.filter(
            is_active=True,
            profile__approval_status=MemberProfile.ApprovalStatus.APPROVED,
        )
    if role:
        queryset = queryset.filter(role=role)
    if search:
        queryset = queryset.filter(
            Q(email__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(profile__display_name__icontains=search)
        )
    return queryset


def get_invitations_queryset(
    *,
    status: str | None = None,
    search: str | None = None,
) -> QuerySet[Invitation]:
    queryset = Invitation.objects.select_related("invited_by").order_by("-created_at")
    if status:
        queryset = queryset.filter(status=status)
    if search:
        queryset = queryset.filter(email__icontains=search)
    return queryset


def get_invitations_for_user(
    *,
    user: User,
    status: str | None = None,
) -> QuerySet[Invitation]:
    queryset = (
        Invitation.objects.select_related("invited_by")
        .filter(email=user.email)
        .order_by("-created_at")
    )
    if status:
        queryset = queryset.filter(status=status)
    if status == Invitation.Status.PENDING:
        queryset = queryset.filter(expires_at__gt=timezone.now())
    return queryset


def get_visible_member_requests_queryset(
    *,
    viewer: User,
    status: str | None = None,
) -> QuerySet[MemberRequest]:
    queryset = MemberRequest.objects.select_related(
        "user", "user__profile", "reviewed_by"
    ).order_by("-created_at")
    is_admin = viewer.role in TEAM_ADMIN_ROLES and viewer.is_active
    if not is_admin:
        queryset = queryset.filter(user=viewer)
    if status:
        queryset = queryset.filter(status=status)
    return queryset
