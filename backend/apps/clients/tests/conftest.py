import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.conftest import create_test_user
from apps.clients.services.client_service import create_client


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
def client_record(db, admin_user):
    return create_client(
        actor=admin_user,
        data={
            "name": "Acme Corp",
            "organization_name": "Acme Corporation",
            "primary_email": "hello@acme.test",
            "primary_phone": "0917-000-1111",
            "industry": "Software",
        },
    )
