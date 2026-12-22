"""Role and account-state permission classes for the accounts API."""

from rest_framework.permissions import BasePermission

from apps.accounts.models import MemberProfile, User

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)


def user_is_approved_member(user) -> bool:
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if user.role == User.Role.ADMIN:
        return True
    profile = getattr(user, "profile", None)
    return profile is not None and profile.approval_status == MemberProfile.ApprovalStatus.APPROVED


class IsApprovedMember(BasePermission):
    message = "Only approved team members can access this resource."

    def has_permission(self, request, view) -> bool:
        return user_is_approved_member(request.user)


class IsAdminRole(BasePermission):
    message = "Only an Administrator can perform this action."

    def has_permission(self, request, view) -> bool:
        return user_is_approved_member(request.user) and request.user.role == User.Role.ADMIN


class IsAdminOrCoAdminRole(BasePermission):
    message = "Only an Administrator or Co-Administrator can perform this action."

    def has_permission(self, request, view) -> bool:
        return user_is_approved_member(request.user) and request.user.role in TEAM_ADMIN_ROLES


class IsJoinRequestOwnerOrAdmin(BasePermission):
    message = "You can only access your own join request."

    def has_object_permission(self, request, view, obj) -> bool:
        if user_is_approved_member(request.user) and request.user.role in TEAM_ADMIN_ROLES:
            return True
        return obj.user_id == request.user.id
