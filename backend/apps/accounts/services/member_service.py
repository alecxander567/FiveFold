"""Member profile, approval, and role services."""

from typing import Any

from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import MemberProfile, MemberRequest, User
from apps.audit.services import record_audit_event
from common.exceptions import DomainError, NotFoundError, PermissionDeniedError

ApprovalStatus = MemberProfile.ApprovalStatus


def _assert_role(actor: User, allowed_roles: tuple[str, ...]) -> None:
    if actor.role not in allowed_roles:
        raise PermissionDeniedError("You do not have permission to perform this action.")


def assert_team_admin(actor: User) -> None:
    _assert_role(actor, (User.Role.ADMIN, User.Role.CO_ADMIN))


def _get_member(user_id: object) -> User:
    try:
        return User.objects.select_related("profile").get(pk=user_id)
    except User.DoesNotExist as exc:
        raise NotFoundError("Member not found.") from exc


def _get_or_create_profile(user: User) -> MemberProfile:
    profile = MemberProfile.objects.filter(user=user).first()
    if profile is None:
        profile = MemberProfile.objects.create(
            user=user,
            display_name=user.get_full_name(),
            approval_status=(
                ApprovalStatus.APPROVED if user.role == User.Role.ADMIN else ApprovalStatus.PENDING
            ),
        )
    return profile


def _sync_pending_join_request(
    *,
    user: User,
    actor: User,
    status: str,
    review_notes: str,
    now,
) -> None:
    MemberRequest.objects.filter(user=user, status=MemberRequest.Status.PENDING).update(
        status=status,
        pending_user_key=None,
        reviewed_by=actor,
        reviewed_at=now,
        review_notes=review_notes,
        updated_at=now,
    )


def approve_member(
    *,
    actor: User,
    user_id: object,
    request: HttpRequest | None = None,
) -> User:
    assert_team_admin(actor)
    user = _get_member(user_id)
    if user.role == User.Role.ADMIN:
        raise DomainError("Administrator accounts do not need approval.")
    profile = _get_or_create_profile(user)
    if profile.approval_status != ApprovalStatus.PENDING:
        raise DomainError("Only pending accounts can be approved.")

    now = timezone.now()
    before = {"approval_status": profile.approval_status, "is_active": user.is_active}
    with transaction.atomic():
        profile.approval_status = ApprovalStatus.APPROVED
        if profile.joined_on is None:
            profile.joined_on = timezone.localdate()
        profile.save(update_fields=["approval_status", "joined_on", "updated_at"])
        user.is_active = True
        user.save(update_fields=["is_active"])
        _sync_pending_join_request(
            user=user,
            actor=actor,
            status=MemberRequest.Status.APPROVED,
            review_notes="",
            now=now,
        )
        record_audit_event(
            action="member.approved",
            target_type="member",
            target_id=user.id,
            actor=actor,
            before=before,
            after={"approval_status": ApprovalStatus.APPROVED, "is_active": True},
            request=request,
        )
    return _get_member(user_id)


def reject_member(
    *,
    actor: User,
    user_id: object,
    review_notes: str = "",
    request: HttpRequest | None = None,
) -> User:
    assert_team_admin(actor)
    user = _get_member(user_id)
    if user.role == User.Role.ADMIN:
        raise DomainError("Administrator accounts cannot be rejected.")
    profile = _get_or_create_profile(user)
    if profile.approval_status != ApprovalStatus.PENDING:
        raise DomainError("Only pending accounts can be rejected.")

    now = timezone.now()
    before = {"approval_status": profile.approval_status, "is_active": user.is_active}
    with transaction.atomic():
        profile.approval_status = ApprovalStatus.REJECTED
        profile.save(update_fields=["approval_status", "updated_at"])
        user.is_active = False
        user.save(update_fields=["is_active"])
        _sync_pending_join_request(
            user=user,
            actor=actor,
            status=MemberRequest.Status.REJECTED,
            review_notes=review_notes,
            now=now,
        )
        record_audit_event(
            action="member.rejected",
            target_type="member",
            target_id=user.id,
            actor=actor,
            before=before,
            after={"approval_status": ApprovalStatus.REJECTED, "is_active": False},
            request=request,
        )
    return _get_member(user_id)


def suspend_member(
    *,
    actor: User,
    user_id: object,
    request: HttpRequest | None = None,
) -> User:
    assert_team_admin(actor)
    user = _get_member(user_id)
    profile = _get_or_create_profile(user)
    if profile.approval_status != ApprovalStatus.APPROVED:
        raise DomainError("Only approved members can be suspended.")
    if user.role == User.Role.ADMIN:
        raise DomainError("Administrator accounts cannot be suspended.")

    before = {"approval_status": profile.approval_status, "is_active": user.is_active}
    with transaction.atomic():
        profile.approval_status = ApprovalStatus.SUSPENDED
        profile.save(update_fields=["approval_status", "updated_at"])
        user.is_active = False
        user.save(update_fields=["is_active"])
        record_audit_event(
            action="member.suspended",
            target_type="member",
            target_id=user.id,
            actor=actor,
            before=before,
            after={"approval_status": ApprovalStatus.SUSPENDED, "is_active": False},
            request=request,
        )
    return _get_member(user_id)


def activate_member(
    *,
    actor: User,
    user_id: object,
    request: HttpRequest | None = None,
) -> User:
    assert_team_admin(actor)
    user = _get_member(user_id)
    profile = _get_or_create_profile(user)
    if profile.approval_status not in (ApprovalStatus.SUSPENDED, ApprovalStatus.REJECTED):
        raise DomainError("Only suspended or rejected accounts can be activated.")

    before = {"approval_status": profile.approval_status, "is_active": user.is_active}
    with transaction.atomic():
        profile.approval_status = ApprovalStatus.APPROVED
        if profile.joined_on is None:
            profile.joined_on = timezone.localdate()
        profile.save(update_fields=["approval_status", "joined_on", "updated_at"])
        user.is_active = True
        user.save(update_fields=["is_active"])
        record_audit_event(
            action="member.activated",
            target_type="member",
            target_id=user.id,
            actor=actor,
            before=before,
            after={"approval_status": ApprovalStatus.APPROVED, "is_active": True},
            request=request,
        )
    return _get_member(user_id)


def change_role(
    *,
    actor: User,
    user_id: object,
    new_role: str,
    request: HttpRequest | None = None,
) -> User:
    """Promote an approved Member to Co-Administrator. Administrator only."""
    if actor.role != User.Role.ADMIN:
        raise PermissionDeniedError("Only an Administrator can change roles.")
    if new_role != User.Role.CO_ADMIN:
        raise DomainError("Only promotion to Co-Administrator is allowed.")

    user = _get_member(user_id)
    profile = getattr(user, "profile", None)
    is_approved = profile is not None and profile.approval_status == ApprovalStatus.APPROVED
    if user.role != User.Role.MEMBER or not is_approved or not user.is_active:
        raise DomainError("Only an approved active Member can be promoted to Co-Administrator.")

    before = {"role": user.role}
    with transaction.atomic():
        user.role = User.Role.CO_ADMIN
        user.save(update_fields=["role"])
        record_audit_event(
            action="member.role_changed",
            target_type="member",
            target_id=user.id,
            actor=actor,
            before=before,
            after={"role": user.role},
            request=request,
        )
    return _get_member(user_id)


def update_own_profile(
    *,
    user: User,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> User:
    """Update fields a member may edit on their own account and profile."""
    user_fields = {"first_name", "last_name"}
    profile_fields = {"display_name", "phone", "job_title", "bio", "availability_status"}
    profile = _get_or_create_profile(user)

    with transaction.atomic():
        changed_user_fields: list[str] = []
        for field in user_fields:
            if field in data:
                setattr(user, field, data[field])
                changed_user_fields.append(field)
        if changed_user_fields:
            user.save(update_fields=changed_user_fields)

        changed_profile_fields: list[str] = []
        for field in profile_fields:
            if field in data:
                setattr(profile, field, data[field])
                changed_profile_fields.append(field)
        if changed_profile_fields:
            profile.save(update_fields=[*changed_profile_fields, "updated_at"])

    return _get_member(user.id)
