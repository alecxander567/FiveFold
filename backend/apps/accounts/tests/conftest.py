import pytest
from rest_framework.test import APIClient

from apps.accounts.models import MemberProfile, User

PASSWORD = "Str0ng-Pass-123!"


def create_test_user(
    email: str,
    *,
    role: str = User.Role.MEMBER,
    approval_status: str | None = MemberProfile.ApprovalStatus.APPROVED,
    is_active: bool = True,
) -> User:
    user = User.objects.create_user(
        email=email,
        password=PASSWORD,
        role=role,
        is_active=is_active,
    )
    if approval_status is not None:
        MemberProfile.objects.create(
            user=user,
            display_name=email.split("@")[0].title(),
            approval_status=approval_status,
        )
    return user


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def admin_user(db) -> User:
    return create_test_user("admin@example.com", role=User.Role.ADMIN)


@pytest.fixture
def co_admin_user(db) -> User:
    return create_test_user("coadmin@example.com", role=User.Role.CO_ADMIN)


@pytest.fixture
def member_user(db) -> User:
    return create_test_user("member@example.com")


@pytest.fixture
def pending_user(db) -> User:
    return create_test_user(
        "pending@example.com",
        approval_status=MemberProfile.ApprovalStatus.PENDING,
    )


@pytest.fixture
def rejected_user(db) -> User:
    return create_test_user(
        "rejected@example.com",
        approval_status=MemberProfile.ApprovalStatus.REJECTED,
        is_active=False,
    )


@pytest.fixture
def suspended_user(db) -> User:
    return create_test_user(
        "suspended@example.com",
        approval_status=MemberProfile.ApprovalStatus.SUSPENDED,
        is_active=False,
    )
