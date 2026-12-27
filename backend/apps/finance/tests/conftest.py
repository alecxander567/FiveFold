from datetime import date, timedelta

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.conftest import create_test_user
from apps.clients.services.client_service import create_client
from apps.finance.models import ExpenseCategory
from apps.projects.services.project_service import create_project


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
def other_member_user(db) -> User:
    return create_test_user("other@example.com")


@pytest.fixture
def client_record(db, admin_user):
    return create_client(
        actor=admin_user,
        data={
            "name": "Acme Corp",
            "organization_name": "Acme Corporation",
            "primary_email": "hello@acme.test",
        },
    )


@pytest.fixture
def other_client(db, admin_user):
    return create_client(
        actor=admin_user,
        data={
            "name": "Other Co",
            "primary_email": "other@example.test",
        },
    )


@pytest.fixture
def project(db, admin_user, client_record):
    today = date.today()
    return create_project(
        actor=admin_user,
        data={
            "client": client_record,
            "name": "Acme Website",
            "summary": "Company website build",
            "status": "planning",
            "start_date": today,
            "target_end_date": today + timedelta(days=30),
        },
    )


@pytest.fixture
def category(db) -> ExpenseCategory:
    category, _ = ExpenseCategory.objects.get_or_create(
        code="hosting",
        defaults={"name": "Hosting", "is_active": True, "is_recurring": True},
    )
    return category
