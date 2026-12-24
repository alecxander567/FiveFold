from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import MemberProfile, User
from apps.accounts.tests.conftest import create_test_user
from apps.client_requests.models import RequestTemplate
from apps.client_requests.selectors.form_selectors import (
    get_latest_version,
)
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
def pending_user(db) -> User:
    return create_test_user(
        "pending@example.com",
        approval_status=MemberProfile.ApprovalStatus.PENDING,
    )


@pytest.fixture
def seeded_template(db) -> RequestTemplate:
    return RequestTemplate.objects.get(is_default=True)


@pytest.fixture
def seeded_version(seeded_template):
    return get_latest_version(seeded_template.id)


@pytest.fixture
def client_record(db, admin_user):
    return create_client(
        actor=admin_user,
        data={
            "name": "Acme Corp",
            "organization_name": "Acme Corporation",
            "primary_email": "hello@acme.test",
            "primary_phone": "0917-000-1111",
        },
    )


def valid_answers(**overrides: Any) -> dict[str, Any]:
    answers: dict[str, Any] = {
        "project_type": "website",
        "project_details": "We need a company website with a contact form.",
        "estimated_budget": "25k_50k",
        "timeline_start": "2026-01-10",
        "timeline_end": "2026-02-20",
        "features": ["responsive", "user_accounts"],
    }
    answers.update(overrides)
    return answers


def valid_submission_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "submitted_name": "Jane Prospect",
        "submitted_email": "jane@prospect.test",
        "submitted_phone": "0917-111-2222",
        "answers": valid_answers(),
    }
    payload.update(overrides)
    return payload


def custom_template_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "name": "Custom Intake",
        "description": "A custom form.",
        "questions": [
            {
                "key": "company",
                "label": "Company",
                "question_type": "short_text",
                "is_required": True,
            },
            {
                "key": "services",
                "label": "Services",
                "question_type": "multiple_choice",
                "is_required": False,
                "options": [
                    {"value": "web", "label": "Web"},
                    {"value": "app", "label": "App"},
                ],
            },
            {
                "key": "urgent",
                "label": "Is this urgent?",
                "question_type": "yes_no",
                "is_required": False,
            },
            {
                "key": "notes",
                "label": "Notes",
                "question_type": "long_text",
                "is_required": False,
            },
        ],
    }
    payload.update(overrides)
    return payload
