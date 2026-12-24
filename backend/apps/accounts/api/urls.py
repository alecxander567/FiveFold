"""API URLs for the accounts domain (mounted under /api/v1/)."""

from django.urls import path

from apps.accounts.api.views.auth import (
    InvitationAcceptView,
    InvitationPublicView,
    LoginView,
    LogoutView,
    MeProfileView,
    MeView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    RegisterView,
)
from apps.accounts.api.views.invitations import (
    InvitationAcceptInAppView,
    InvitationListCreateView,
    InvitationRevokeView,
    MyInvitationListView,
)
from apps.accounts.api.views.member_requests import (
    MemberRequestApproveView,
    MemberRequestDetailView,
    MemberRequestListCreateView,
    MemberRequestRejectView,
    MemberRequestWithdrawView,
)
from apps.accounts.api.views.members import (
    ActivateMemberView,
    ApproveMemberView,
    MemberDetailView,
    MemberListView,
    MemberRoleView,
    RejectMemberView,
    SuspendMemberView,
)

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path(
        "auth/password-reset/",
        PasswordResetRequestView.as_view(),
        name="auth-password-reset",
    ),
    path(
        "auth/password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="auth-password-reset-confirm",
    ),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path(
        "auth/invitations/<str:token>/",
        InvitationPublicView.as_view(),
        name="auth-invitation-detail",
    ),
    path(
        "auth/invitations/<str:token>/accept/",
        InvitationAcceptView.as_view(),
        name="auth-invitation-accept",
    ),
    path("members/", MemberListView.as_view(), name="member-list"),
    path("members/me/", MeProfileView.as_view(), name="member-me"),
    path(
        "members/invitations/",
        InvitationListCreateView.as_view(),
        name="invitation-list-create",
    ),
    path(
        "members/invitations/mine/",
        MyInvitationListView.as_view(),
        name="invitation-mine",
    ),
    path(
        "members/invitations/<uuid:pk>/accept/",
        InvitationAcceptInAppView.as_view(),
        name="invitation-accept-in-app",
    ),
    path(
        "members/invitations/<uuid:pk>/revoke/",
        InvitationRevokeView.as_view(),
        name="invitation-revoke",
    ),
    path(
        "members/join-requests/",
        MemberRequestListCreateView.as_view(),
        name="member-request-list-create",
    ),
    path(
        "members/join-requests/<uuid:pk>/",
        MemberRequestDetailView.as_view(),
        name="member-request-detail",
    ),
    path(
        "members/join-requests/<uuid:pk>/withdraw/",
        MemberRequestWithdrawView.as_view(),
        name="member-request-withdraw",
    ),
    path(
        "members/join-requests/<uuid:pk>/approve/",
        MemberRequestApproveView.as_view(),
        name="member-request-approve",
    ),
    path(
        "members/join-requests/<uuid:pk>/reject/",
        MemberRequestRejectView.as_view(),
        name="member-request-reject",
    ),
    path("members/<uuid:pk>/", MemberDetailView.as_view(), name="member-detail"),
    path(
        "members/<uuid:pk>/approve/",
        ApproveMemberView.as_view(),
        name="member-approve",
    ),
    path(
        "members/<uuid:pk>/reject/",
        RejectMemberView.as_view(),
        name="member-reject",
    ),
    path(
        "members/<uuid:pk>/suspend/",
        SuspendMemberView.as_view(),
        name="member-suspend",
    ),
    path(
        "members/<uuid:pk>/activate/",
        ActivateMemberView.as_view(),
        name="member-activate",
    ),
    path(
        "members/<uuid:pk>/role/",
        MemberRoleView.as_view(),
        name="member-role",
    ),
]
