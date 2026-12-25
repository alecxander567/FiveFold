from datetime import date, timedelta

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.conftest import create_test_user
from apps.clients.services.client_service import create_client
from apps.projects.services.project_service import add_project_member, create_project
from apps.tasks.services.task_service import create_task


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
def project(db, admin_user, client_record):
    today = date.today()
    return create_project(
        actor=admin_user,
        data={
            "client": client_record,
            "name": "Acme Website",
            "summary": "Company website build",
            "description": "Build the site.",
            "status": "planning",
            "start_date": today,
            "target_end_date": today + timedelta(days=30),
        },
    )


@pytest.fixture
def task(db, admin_user, project, member_user):
    add_project_member(
        actor=admin_user,
        project_id=project.id,
        user=member_user,
        project_role="developer",
    )
    today = date.today()
    return create_task(
        actor=admin_user,
        data={
            "project": project,
            "title": "Build homepage",
            "description": "Create the landing page.",
            "start_date": today,
            "due_date": today + timedelta(days=5),
            "assignee": member_user,
        },
    )
