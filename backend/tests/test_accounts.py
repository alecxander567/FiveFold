import pytest

from apps.accounts.models import MemberProfile, User


@pytest.mark.django_db
def test_create_user_defaults_to_member_role():
    user = User.objects.create_user(email="Member@Example.com", password="test-pass-123")

    assert user.role == User.Role.MEMBER
    assert user.email == "member@example.com"
    assert user.is_active is True
    assert user.is_staff is False
    assert user.check_password("test-pass-123")


@pytest.mark.django_db
def test_create_user_requires_email():
    with pytest.raises(ValueError):
        User.objects.create_user(email="", password="test-pass-123")


@pytest.mark.django_db
def test_create_superuser_is_admin():
    user = User.objects.create_superuser(email="admin@example.com", password="test-pass-123")

    assert user.role == User.Role.ADMIN
    assert user.is_staff is True
    assert user.is_superuser is True
    assert user.profile.approval_status == MemberProfile.ApprovalStatus.APPROVED


@pytest.mark.django_db
def test_email_is_unique():
    User.objects.create_user(email="member@example.com", password="test-pass-123")

    from django.db import IntegrityError

    with pytest.raises(IntegrityError):
        User.objects.create_user(email="member@example.com", password="test-pass-456")
