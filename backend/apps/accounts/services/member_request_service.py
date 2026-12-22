"""Join request services."""

from django.db import IntegrityError, transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import MemberProfile, MemberRequest, User
from apps.accounts.services.member_service import _get_member, assert_team_admin
from apps.audit.services import record_audit_event
from common.exceptions import (
    ConflictError,
    DomainError,
    NotFoundError,
    PermissionDeniedError,
)

ApprovalStatus = MemberProfile.ApprovalStatus


def _get_request(request_id: object) -> MemberRequest:
    try:
        return MemberRequest.objects.select_related("user", "user__profile", "reviewed_by").get(
            pk=request_id
        )
    except MemberRequest.DoesNotExist as exc:
        raise NotFoundError("Join request not found.") from exc


def submit_join_request(
    *,
    user: User,
    message: str = "",
    portfolio_url: str = "",
    portfolio_file_key: str = "",
    resume_file_key: str = "",
    request: HttpRequest | None = None,
) -> MemberRequest:
    profile = MemberProfile.objects.filter(user=user).first()
    if profile is not None and profile.approval_status == ApprovalStatus.APPROVED:
        raise DomainError("You are already an approved member.")

    if MemberRequest.objects.filter(user=user, status=MemberRequest.Status.PENDING).exists():
        raise ConflictError("You already have a pending join request.")

    try:
        with transaction.atomic():
            member_request = MemberRequest.objects.create(
                user=user,
                message=message,
                portfolio_url=portfolio_url,
                portfolio_file_key=portfolio_file_key,
                resume_file_key=resume_file_key,
                pending_user_key=user.id,
                status=MemberRequest.Status.PENDING,
            )
            record_audit_event(
                action="member_request.submitted",
                target_type="member_request",
                target_id=member_request.id,
                actor=user,
                after={
                    "status": member_request.status,
                    "has_portfolio_url": bool(portfolio_url),
                    "has_portfolio_file": bool(portfolio_file_key),
                    "has_resume_file": bool(resume_file_key),
                },
                request=request,
            )
    except IntegrityError as exc:
        raise ConflictError("You already have a pending join request.") from exc
    return _get_request(member_request.id)


def withdraw_join_request(
    *,
    user: User,
    request_id: object,
    request: HttpRequest | None = None,
) -> MemberRequest:
    member_request = _get_request(request_id)
    if member_request.user_id != user.id:
        raise PermissionDeniedError("You can only withdraw your own join request.")
    if member_request.status != MemberRequest.Status.PENDING:
        raise DomainError("Only pending join requests can be withdrawn.")

    with transaction.atomic():
        member_request.status = MemberRequest.Status.WITHDRAWN
        member_request.pending_user_key = None
        member_request.save(update_fields=["status", "pending_user_key", "updated_at"])
        record_audit_event(
            action="member_request.withdrawn",
            target_type="member_request",
            target_id=member_request.id,
            actor=user,
            before={"status": "pending"},
            after={"status": member_request.status},
            request=request,
        )
    return _get_request(request_id)


def approve_join_request(
    *,
    actor: User,
    request_id: object,
    review_notes: str = "",
    request: HttpRequest | None = None,
) -> MemberRequest:
    assert_team_admin(actor)
    member_request = _get_request(request_id)
    if member_request.status != MemberRequest.Status.PENDING:
        raise DomainError("Only pending join requests can be approved.")

    user = _get_member(member_request.user_id)
    profile = MemberProfile.objects.filter(user=user).first()
    if profile is None:
        profile = MemberProfile.objects.create(
            user=user,
            display_name=user.get_full_name(),
            approval_status=ApprovalStatus.PENDING,
        )

    now = timezone.now()
    with transaction.atomic():
        member_request.status = MemberRequest.Status.APPROVED
        member_request.reviewed_by = actor
        member_request.reviewed_at = now
        member_request.review_notes = review_notes
        member_request.pending_user_key = None
        member_request.save(
            update_fields=[
                "status",
                "pending_user_key",
                "reviewed_by",
                "reviewed_at",
                "review_notes",
                "updated_at",
            ]
        )
        profile.approval_status = ApprovalStatus.APPROVED
        if profile.joined_on is None:
            profile.joined_on = timezone.localdate()
        profile.save(update_fields=["approval_status", "joined_on", "updated_at"])
        user.is_active = True
        user.save(update_fields=["is_active"])
        record_audit_event(
            action="member_request.approved",
            target_type="member_request",
            target_id=member_request.id,
            actor=actor,
            before={"status": "pending"},
            after={"status": MemberRequest.Status.APPROVED, "user_id": str(user.id)},
            request=request,
        )
    return _get_request(request_id)


def reject_join_request(
    *,
    actor: User,
    request_id: object,
    review_notes: str = "",
    request: HttpRequest | None = None,
) -> MemberRequest:
    assert_team_admin(actor)
    member_request = _get_request(request_id)
    if member_request.status != MemberRequest.Status.PENDING:
        raise DomainError("Only pending join requests can be rejected.")

    user = _get_member(member_request.user_id)
    profile = MemberProfile.objects.filter(user=user).first()

    now = timezone.now()
    with transaction.atomic():
        member_request.status = MemberRequest.Status.REJECTED
        member_request.reviewed_by = actor
        member_request.reviewed_at = now
        member_request.review_notes = review_notes
        member_request.pending_user_key = None
        member_request.save(
            update_fields=[
                "status",
                "pending_user_key",
                "reviewed_by",
                "reviewed_at",
                "review_notes",
                "updated_at",
            ]
        )
        if profile is not None and profile.approval_status == ApprovalStatus.PENDING:
            profile.approval_status = ApprovalStatus.REJECTED
            profile.save(update_fields=["approval_status", "updated_at"])
        user.is_active = False
        user.save(update_fields=["is_active"])
        record_audit_event(
            action="member_request.rejected",
            target_type="member_request",
            target_id=member_request.id,
            actor=actor,
            before={"status": "pending"},
            after={"status": MemberRequest.Status.REJECTED, "user_id": str(user.id)},
            request=request,
        )
    return _get_request(request_id)
