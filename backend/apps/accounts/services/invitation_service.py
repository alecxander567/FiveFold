"""Invitation lifecycle services.

Invitations invite an existing account to join the team. Accepting an
invitation never creates an account or changes a password.
"""

import hashlib
import secrets
from datetime import datetime, timedelta

from django.db import IntegrityError, transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import Invitation, MemberProfile, MemberRequest, User
from apps.accounts.services.auth_service import normalize_email
from apps.audit.services import record_audit_event
from common.exceptions import ConflictError, DomainError, NotFoundError, PermissionDeniedError

INVITATION_DEFAULT_TTL = timedelta(days=7)
ApprovalStatus = MemberProfile.ApprovalStatus
TEAM_MEMBER_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)


def generate_invitation_token() -> str:
    return secrets.token_urlsafe(32)


def hash_invitation_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _assert_admin_or_co_admin(actor: User) -> None:
    if actor.role not in TEAM_MEMBER_ROLES:
        raise PermissionDeniedError(
            "Only an Administrator or Co-Administrator can manage invitations."
        )


def _is_team_member(user: User) -> bool:
    profile = getattr(user, "profile", None)
    return user.role in TEAM_MEMBER_ROLES or (
        profile is not None and profile.approval_status == ApprovalStatus.APPROVED
    )


def _get_account_for_invitation(email: str) -> User:
    user = User.objects.select_related("profile").filter(email=email).first()
    if user is None:
        raise DomainError(
            "No account exists for this email. Ask the person to sign up before you invite them."
        )
    if _is_team_member(user):
        raise DomainError("This account is already a team member.")
    return user


def create_invitation(
    *,
    actor: User,
    email: str,
    expires_at: datetime | None = None,
    request: HttpRequest | None = None,
) -> tuple[Invitation, str]:
    """Create an invitation for an existing account and return the raw token once."""
    _assert_admin_or_co_admin(actor)
    email = normalize_email(email)
    _get_account_for_invitation(email)

    now = timezone.now()
    Invitation.objects.filter(
        email=email,
        status=Invitation.Status.PENDING,
        expires_at__lte=now,
    ).update(status=Invitation.Status.EXPIRED, pending_email_key=None)

    if Invitation.objects.filter(email=email, status=Invitation.Status.PENDING).exists():
        raise ConflictError("A pending invitation already exists for this email.")

    expires_at = expires_at or (now + INVITATION_DEFAULT_TTL)
    if expires_at <= now:
        raise DomainError("Invitation expiry must be in the future.")

    raw_token = generate_invitation_token()
    try:
        with transaction.atomic():
            invitation = Invitation.objects.create(
                email=email,
                pending_email_key=email,
                token_hash=hash_invitation_token(raw_token),
                invited_by=actor,
                expires_at=expires_at,
                status=Invitation.Status.PENDING,
            )
            record_audit_event(
                action="invitation.created",
                target_type="invitation",
                target_id=invitation.id,
                actor=actor,
                after={"email": email, "expires_at": expires_at.isoformat()},
                request=request,
            )
    except IntegrityError as exc:
        raise ConflictError("A pending invitation already exists for this email.") from exc
    return invitation, raw_token


def revoke_invitation(
    *,
    actor: User,
    invitation_id: object,
    request: HttpRequest | None = None,
) -> Invitation:
    _assert_admin_or_co_admin(actor)
    invitation = Invitation.objects.filter(pk=invitation_id).first()
    if invitation is None:
        raise NotFoundError("Invitation not found.")
    if invitation.status != Invitation.Status.PENDING:
        raise DomainError("Only pending invitations can be revoked.")

    now = timezone.now()
    if now >= invitation.expires_at:
        invitation.status = Invitation.Status.EXPIRED
        invitation.pending_email_key = None
        invitation.save(update_fields=["status", "pending_email_key", "updated_at"])
        raise DomainError("Invitation has expired.")

    with transaction.atomic():
        invitation.status = Invitation.Status.REVOKED
        invitation.revoked_at = now
        invitation.pending_email_key = None
        invitation.save(update_fields=["status", "revoked_at", "pending_email_key", "updated_at"])
        record_audit_event(
            action="invitation.revoked",
            target_type="invitation",
            target_id=invitation.id,
            actor=actor,
            after={"email": invitation.email, "status": invitation.status},
            request=request,
        )
    return invitation


def _validate_invitation_state(invitation: Invitation) -> Invitation:
    if invitation.is_expired():
        invitation.status = Invitation.Status.EXPIRED
        invitation.pending_email_key = None
        invitation.save(update_fields=["status", "pending_email_key", "updated_at"])

    if invitation.status == Invitation.Status.REVOKED:
        raise DomainError("This invitation has been revoked.")
    if invitation.status == Invitation.Status.EXPIRED:
        raise DomainError("This invitation has expired.")
    if invitation.status == Invitation.Status.ACCEPTED:
        raise DomainError("This invitation was already accepted.")
    return invitation


def get_invitation_for_token(raw_token: str) -> Invitation:
    """Look up an invitation by raw token, expire it if needed, and validate state."""
    invitation = (
        Invitation.objects.select_related("invited_by")
        .filter(token_hash=hash_invitation_token(raw_token))
        .first()
    )
    if invitation is None:
        raise NotFoundError("Invitation not found.")
    return _validate_invitation_state(invitation)


def accept_invitation(
    *,
    raw_token: str,
    user: User,
    request: HttpRequest | None = None,
) -> User:
    """Join an existing account to the team using an invitation token."""
    invitation = get_invitation_for_token(raw_token)
    return _accept_valid_invitation(invitation=invitation, user=user, request=request)


def accept_invitation_by_id(
    *,
    invitation_id: object,
    user: User,
    request: HttpRequest | None = None,
) -> User:
    """Join an existing account to the team using an in-app invitation."""
    invitation = Invitation.objects.select_related("invited_by").filter(pk=invitation_id).first()
    if invitation is None:
        raise NotFoundError("Invitation not found.")
    _validate_invitation_state(invitation)
    return _accept_valid_invitation(invitation=invitation, user=user, request=request)


def _accept_valid_invitation(
    *,
    invitation: Invitation,
    user: User,
    request: HttpRequest | None = None,
) -> User:
    if normalize_email(user.email) != invitation.email:
        raise PermissionDeniedError("This invitation belongs to a different email address.")

    user = User.objects.select_related("profile").get(pk=user.pk)
    if _is_team_member(user):
        raise DomainError("You are already a team member.")

    profile = getattr(user, "profile", None)
    now = timezone.now()
    with transaction.atomic():
        if profile is None:
            profile = MemberProfile(user=user, display_name=user.get_full_name())
        profile.approval_status = ApprovalStatus.APPROVED
        if profile.joined_on is None:
            profile.joined_on = timezone.localdate()
        profile.save()
        user.is_active = True
        user.save(update_fields=["is_active"])
        MemberRequest.objects.filter(user=user, status=MemberRequest.Status.PENDING).update(
            status=MemberRequest.Status.APPROVED,
            pending_user_key=None,
            reviewed_by=invitation.invited_by,
            reviewed_at=now,
            updated_at=now,
        )
        invitation.status = Invitation.Status.ACCEPTED
        invitation.accepted_at = now
        invitation.accepted_by = user
        invitation.pending_email_key = None
        invitation.save(
            update_fields=[
                "status",
                "accepted_at",
                "accepted_by",
                "pending_email_key",
                "updated_at",
            ]
        )
        record_audit_event(
            action="invitation.accepted",
            target_type="invitation",
            target_id=invitation.id,
            actor=user,
            after={"email": invitation.email, "user_id": str(user.id)},
            request=request,
        )
    return User.objects.select_related("profile").get(pk=user.pk)
