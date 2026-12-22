from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import Invitation, MemberProfile, MemberRequest, User
from apps.accounts.services import (
    auth_service,
    invitation_service,
    member_request_service,
    member_service,
)
from apps.accounts.tests.conftest import PASSWORD, create_test_user
from apps.audit.models import AuditEvent
from common.exceptions import (
    ConflictError,
    DomainError,
    NotFoundError,
    PermissionDeniedError,
)

pytestmark = pytest.mark.django_db


# --- Registration and authentication -------------------------------------------------


def test_register_account_creates_pending_profile():
    user = auth_service.register_account(
        email="New.Member@Example.com",
        password=PASSWORD,
        first_name="New",
        last_name="Member",
    )

    assert user.email == "new.member@example.com"
    assert user.role == User.Role.MEMBER
    assert user.is_active is True
    assert user.profile.approval_status == MemberProfile.ApprovalStatus.PENDING


def test_register_account_rejects_duplicate_email(member_user):
    with pytest.raises(DomainError):
        auth_service.register_account(email="member@example.com", password=PASSWORD)


def test_register_account_rejects_weak_password():
    with pytest.raises(DomainError):
        auth_service.register_account(email="weak@example.com", password="123")


def test_authenticate_user_rejects_wrong_password(member_user):
    with pytest.raises(DomainError):
        auth_service.authenticate_user(email="member@example.com", password="wrong")


def test_authenticate_user_rejects_inactive_account(rejected_user):
    with pytest.raises(DomainError):
        auth_service.authenticate_user(email="rejected@example.com", password=PASSWORD)


# --- Invitations ---------------------------------------------------------------------


def _pending_invitee(email: str = "invitee@example.com") -> User:
    return create_test_user(email, approval_status=MemberProfile.ApprovalStatus.PENDING)


def test_create_invitation_stores_hash_and_returns_raw_token_once(admin_user):
    _pending_invitee()
    invitation, raw_token = invitation_service.create_invitation(
        actor=admin_user,
        email="Invitee@Example.com",
    )

    assert raw_token not in invitation.token_hash
    assert invitation.token_hash == invitation_service.hash_invitation_token(raw_token)
    assert invitation.email == "invitee@example.com"
    assert invitation.status == Invitation.Status.PENDING
    assert AuditEvent.objects.filter(action="invitation.created").exists()


def test_create_invitation_requires_existing_account(admin_user):
    with pytest.raises(DomainError):
        invitation_service.create_invitation(actor=admin_user, email="missing@example.com")


def test_create_invitation_rejects_existing_team_member(admin_user, member_user):
    with pytest.raises(DomainError):
        invitation_service.create_invitation(actor=admin_user, email=member_user.email)


def test_member_cannot_create_invitation(member_user):
    with pytest.raises(PermissionDeniedError):
        invitation_service.create_invitation(actor=member_user, email="invitee@example.com")


def test_co_admin_can_create_invitation(co_admin_user):
    _pending_invitee()
    invitation, _raw = invitation_service.create_invitation(
        actor=co_admin_user,
        email="invitee@example.com",
    )

    assert invitation.status == Invitation.Status.PENDING


def test_duplicate_pending_invitation_is_rejected(admin_user):
    _pending_invitee()
    invitation_service.create_invitation(actor=admin_user, email="invitee@example.com")

    with pytest.raises(ConflictError):
        invitation_service.create_invitation(actor=admin_user, email="invitee@example.com")


def test_expired_pending_invitation_is_marked_expired_before_new_one(admin_user):
    _pending_invitee()
    invitation, _raw = invitation_service.create_invitation(
        actor=admin_user,
        email="invitee@example.com",
        expires_at=timezone.now() + timedelta(minutes=1),
    )
    Invitation.objects.filter(pk=invitation.pk).update(
        expires_at=timezone.now() - timedelta(minutes=1)
    )

    new_invitation, _raw2 = invitation_service.create_invitation(
        actor=admin_user,
        email="invitee@example.com",
    )

    invitation.refresh_from_db()
    assert invitation.status == Invitation.Status.EXPIRED
    assert new_invitation.status == Invitation.Status.PENDING


def test_create_invitation_rejects_past_expiry(admin_user):
    _pending_invitee()
    with pytest.raises(DomainError):
        invitation_service.create_invitation(
            actor=admin_user,
            email="invitee@example.com",
            expires_at=timezone.now() - timedelta(minutes=1),
        )


def test_revoke_invitation_blocks_acceptance(admin_user):
    invitee = _pending_invitee()
    invitation, raw_token = invitation_service.create_invitation(
        actor=admin_user,
        email=invitee.email,
    )
    invitation_service.revoke_invitation(actor=admin_user, invitation_id=invitation.id)

    invitation.refresh_from_db()
    assert invitation.status == Invitation.Status.REVOKED
    assert invitation.revoked_at is not None
    with pytest.raises(DomainError):
        invitation_service.accept_invitation(raw_token=raw_token, user=invitee)


def test_accept_expired_invitation_fails(admin_user):
    invitee = _pending_invitee()
    invitation, raw_token = invitation_service.create_invitation(
        actor=admin_user,
        email=invitee.email,
    )
    Invitation.objects.filter(pk=invitation.pk).update(
        expires_at=timezone.now() - timedelta(minutes=1)
    )

    with pytest.raises(DomainError):
        invitation_service.accept_invitation(raw_token=raw_token, user=invitee)


def test_accept_invalid_token_is_not_found(pending_user):
    with pytest.raises(NotFoundError):
        invitation_service.accept_invitation(raw_token="not-a-token", user=pending_user)


def test_accept_invitation_joins_existing_account_to_team(admin_user):
    invitee = _pending_invitee()
    invitation, raw_token = invitation_service.create_invitation(
        actor=admin_user,
        email=invitee.email,
    )
    user_count = User.objects.count()

    accepted = invitation_service.accept_invitation(raw_token=raw_token, user=invitee)

    invitation.refresh_from_db()
    assert invitation.status == Invitation.Status.ACCEPTED
    assert invitation.accepted_at is not None
    assert invitation.accepted_by_id == invitee.id
    assert User.objects.count() == user_count
    assert accepted.id == invitee.id
    assert accepted.profile.approval_status == MemberProfile.ApprovalStatus.APPROVED
    assert accepted.profile.joined_on is not None
    assert accepted.is_active is True
    assert accepted.check_password(PASSWORD)
    audit = AuditEvent.objects.get(action="invitation.accepted")
    assert audit.actor_id == invitee.id
    assert raw_token not in str(audit.after_json)


def test_accept_invitation_requires_matching_account(admin_user):
    invitee = _pending_invitee()
    _invitation, raw_token = invitation_service.create_invitation(
        actor=admin_user,
        email=invitee.email,
    )
    other = create_test_user(
        "other@example.com",
        approval_status=MemberProfile.ApprovalStatus.PENDING,
    )

    with pytest.raises(PermissionDeniedError):
        invitation_service.accept_invitation(raw_token=raw_token, user=other)


def test_accept_invitation_cannot_be_reused(admin_user):
    invitee = _pending_invitee()
    _invitation, raw_token = invitation_service.create_invitation(
        actor=admin_user,
        email=invitee.email,
    )
    invitation_service.accept_invitation(raw_token=raw_token, user=invitee)

    with pytest.raises(DomainError):
        invitation_service.accept_invitation(raw_token=raw_token, user=invitee)


# --- Member approval, suspension, and roles ------------------------------------------


def test_approve_pending_member(admin_user, pending_user):
    user = member_service.approve_member(actor=admin_user, user_id=pending_user.id)

    assert user.profile.approval_status == MemberProfile.ApprovalStatus.APPROVED
    assert user.profile.joined_on is not None
    assert user.is_active is True
    assert AuditEvent.objects.filter(action="member.approved").exists()


def test_approve_requires_admin_or_co_admin(member_user, pending_user):
    with pytest.raises(PermissionDeniedError):
        member_service.approve_member(actor=member_user, user_id=pending_user.id)


def test_approve_only_pending_accounts(member_user, admin_user):
    with pytest.raises(DomainError):
        member_service.approve_member(actor=admin_user, user_id=member_user.id)


def test_reject_pending_member_deactivates_account(admin_user, pending_user):
    user = member_service.reject_member(
        actor=admin_user,
        user_id=pending_user.id,
        review_notes="Not a fit.",
    )

    assert user.profile.approval_status == MemberProfile.ApprovalStatus.REJECTED
    assert user.is_active is False
    assert AuditEvent.objects.filter(action="member.rejected").exists()


def test_suspend_and_activate_member(admin_user, member_user):
    suspended = member_service.suspend_member(actor=admin_user, user_id=member_user.id)
    assert suspended.profile.approval_status == MemberProfile.ApprovalStatus.SUSPENDED
    assert suspended.is_active is False

    activated = member_service.activate_member(actor=admin_user, user_id=member_user.id)
    assert activated.profile.approval_status == MemberProfile.ApprovalStatus.APPROVED
    assert activated.is_active is True


def test_admin_cannot_be_suspended(admin_user):
    with pytest.raises(DomainError):
        member_service.suspend_member(actor=admin_user, user_id=admin_user.id)


def test_admin_promotes_member_to_co_admin(admin_user, member_user):
    user = member_service.change_role(
        actor=admin_user,
        user_id=member_user.id,
        new_role=User.Role.CO_ADMIN,
    )

    assert user.role == User.Role.CO_ADMIN
    audit = AuditEvent.objects.get(action="member.role_changed")
    assert audit.before_json == {"role": User.Role.MEMBER}
    assert audit.after_json == {"role": User.Role.CO_ADMIN}


def test_co_admin_cannot_change_roles(co_admin_user, member_user):
    with pytest.raises(PermissionDeniedError):
        member_service.change_role(
            actor=co_admin_user,
            user_id=member_user.id,
            new_role=User.Role.CO_ADMIN,
        )


def test_role_change_only_allows_promotion_to_co_admin(admin_user, member_user):
    with pytest.raises(DomainError):
        member_service.change_role(
            actor=admin_user,
            user_id=member_user.id,
            new_role=User.Role.ADMIN,
        )


def test_pending_member_cannot_be_promoted(admin_user, pending_user):
    with pytest.raises(DomainError):
        member_service.change_role(
            actor=admin_user,
            user_id=pending_user.id,
            new_role=User.Role.CO_ADMIN,
        )


def test_co_admin_cannot_be_demoted(admin_user, co_admin_user):
    with pytest.raises(DomainError):
        member_service.change_role(
            actor=admin_user,
            user_id=co_admin_user.id,
            new_role=User.Role.CO_ADMIN,
        )


def test_update_own_profile_ignores_protected_fields(member_user):
    updated = member_service.update_own_profile(
        user=member_user,
        data={
            "first_name": "Updated",
            "display_name": "Updated Name",
            "availability_status": MemberProfile.AvailabilityStatus.BUSY,
            "role": User.Role.ADMIN,
            "approval_status": MemberProfile.ApprovalStatus.REJECTED,
        },
    )

    assert updated.first_name == "Updated"
    assert updated.profile.display_name == "Updated Name"
    assert updated.profile.approval_status == MemberProfile.ApprovalStatus.APPROVED
    assert updated.role == User.Role.MEMBER


# --- Join requests -------------------------------------------------------------------


def test_submit_join_request_creates_audit_event(pending_user):
    member_request = member_request_service.submit_join_request(
        user=pending_user,
        message="I would like to join.",
        portfolio_url="https://portfolio.example.com",
    )

    assert member_request.status == MemberRequest.Status.PENDING
    assert AuditEvent.objects.filter(action="member_request.submitted").exists()


def test_approved_member_cannot_submit_join_request(member_user):
    with pytest.raises(DomainError):
        member_request_service.submit_join_request(user=member_user)


def test_duplicate_pending_join_request_is_rejected(pending_user):
    member_request_service.submit_join_request(user=pending_user)

    with pytest.raises(ConflictError):
        member_request_service.submit_join_request(user=pending_user)


def test_withdraw_own_join_request(pending_user):
    member_request = member_request_service.submit_join_request(user=pending_user)

    withdrawn = member_request_service.withdraw_join_request(
        user=pending_user,
        request_id=member_request.id,
    )

    assert withdrawn.status == MemberRequest.Status.WITHDRAWN
    assert AuditEvent.objects.filter(action="member_request.withdrawn").exists()


def test_withdraw_other_users_request_is_denied(pending_user):
    member_request = member_request_service.submit_join_request(user=pending_user)
    other = create_test_user("other@example.com", approval_status=None)

    with pytest.raises(PermissionDeniedError):
        member_request_service.withdraw_join_request(
            user=other,
            request_id=member_request.id,
        )


def test_approve_join_request_activates_account(co_admin_user, pending_user):
    member_request = member_request_service.submit_join_request(user=pending_user)

    approved = member_request_service.approve_join_request(
        actor=co_admin_user,
        request_id=member_request.id,
        review_notes="Welcome.",
    )

    approved.user.refresh_from_db()
    assert approved.status == MemberRequest.Status.APPROVED
    assert approved.reviewed_by_id == co_admin_user.id
    assert approved.reviewed_at is not None
    assert approved.user.profile.approval_status == MemberProfile.ApprovalStatus.APPROVED
    assert approved.user.is_active is True
    assert AuditEvent.objects.filter(action="member_request.approved").exists()


def test_reject_join_request_deactivates_account(admin_user, pending_user):
    member_request = member_request_service.submit_join_request(user=pending_user)

    rejected = member_request_service.reject_join_request(
        actor=admin_user,
        request_id=member_request.id,
        review_notes="Incomplete.",
    )

    rejected.user.refresh_from_db()
    assert rejected.status == MemberRequest.Status.REJECTED
    assert rejected.user.profile.approval_status == MemberProfile.ApprovalStatus.REJECTED
    assert rejected.user.is_active is False
    assert AuditEvent.objects.filter(action="member_request.rejected").exists()


def test_member_cannot_approve_join_request(member_user, pending_user):
    member_request = member_request_service.submit_join_request(user=pending_user)

    with pytest.raises(PermissionDeniedError):
        member_request_service.approve_join_request(
            actor=member_user,
            request_id=member_request.id,
        )


def test_decided_request_cannot_be_approved_twice(admin_user, pending_user):
    member_request = member_request_service.submit_join_request(user=pending_user)
    member_request_service.approve_join_request(
        actor=admin_user,
        request_id=member_request.id,
    )

    with pytest.raises(DomainError):
        member_request_service.approve_join_request(
            actor=admin_user,
            request_id=member_request.id,
        )
