from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import Invitation, MemberProfile, MemberRequest, User
from apps.accounts.tests.conftest import create_test_user


@pytest.mark.django_db
def test_member_profile_defaults_to_pending():
    user = User.objects.create_user(email="new@example.com", password="Str0ng-Pass-123!")
    profile = MemberProfile.objects.create(user=user)

    assert profile.approval_status == MemberProfile.ApprovalStatus.PENDING
    assert profile.availability_status == MemberProfile.AvailabilityStatus.AVAILABLE


@pytest.mark.django_db
def test_unique_pending_invitation_per_email(admin_user):
    now = timezone.now()
    Invitation.objects.create(
        email="invitee@example.com",
        pending_email_key="invitee@example.com",
        token_hash="a" * 64,
        invited_by=admin_user,
        expires_at=now + timedelta(days=1),
    )

    with pytest.raises(IntegrityError), transaction.atomic():
        Invitation.objects.create(
            email="invitee@example.com",
            pending_email_key="invitee@example.com",
            token_hash="b" * 64,
            invited_by=admin_user,
            expires_at=now + timedelta(days=1),
        )


@pytest.mark.django_db
def test_non_pending_invitations_do_not_conflict(admin_user):
    now = timezone.now()
    Invitation.objects.create(
        email="invitee@example.com",
        pending_email_key=None,
        token_hash="a" * 64,
        invited_by=admin_user,
        expires_at=now + timedelta(days=1),
        status=Invitation.Status.REVOKED,
    )
    Invitation.objects.create(
        email="invitee@example.com",
        pending_email_key="invitee@example.com",
        token_hash="b" * 64,
        invited_by=admin_user,
        expires_at=now + timedelta(days=1),
    )

    assert Invitation.objects.filter(email="invitee@example.com").count() == 2


@pytest.mark.django_db
def test_unique_pending_member_request_per_user(pending_user):
    MemberRequest.objects.create(
        user=pending_user,
        pending_user_key=pending_user.id,
        status=MemberRequest.Status.PENDING,
    )

    with pytest.raises(IntegrityError), transaction.atomic():
        MemberRequest.objects.create(
            user=pending_user,
            pending_user_key=pending_user.id,
            status=MemberRequest.Status.PENDING,
        )


@pytest.mark.django_db
def test_decided_member_requests_do_not_conflict():
    user = create_test_user("applicant@example.com", approval_status=None)
    MemberRequest.objects.create(
        user=user,
        pending_user_key=None,
        status=MemberRequest.Status.REJECTED,
    )
    MemberRequest.objects.create(
        user=user,
        pending_user_key=user.id,
        status=MemberRequest.Status.PENDING,
    )

    assert MemberRequest.objects.filter(user=user).count() == 2
