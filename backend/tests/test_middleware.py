"""Request ID and CORS middleware tests."""

import pytest
from django.test import override_settings

from apps.audit.models import AuditEvent


def test_request_id_header_is_generated_and_returned(client):
    response = client.get("/health/")

    assert response.status_code == 200
    assert response["X-Request-ID"]
    assert len(response["X-Request-ID"]) <= 64


def test_incoming_request_id_is_reused(client):
    response = client.get("/health/", HTTP_X_REQUEST_ID="trace-abc-123")

    assert response["X-Request-ID"] == "trace-abc-123"


def test_overlong_request_id_is_truncated(client):
    response = client.get("/health/", HTTP_X_REQUEST_ID="x" * 200)

    assert len(response["X-Request-ID"]) == 64


@pytest.mark.django_db
def test_audit_event_uses_middleware_request_id(client):
    from apps.accounts.models import User
    from apps.accounts.services.member_service import approve_member

    user = User.objects.create_user(
        email="pending-audit@example.com",
        password="Str0ng-Pass-123!",
        role=User.Role.MEMBER,
    )
    admin = User.objects.create_user(
        email="admin-audit@example.com",
        password="Str0ng-Pass-123!",
        role=User.Role.ADMIN,
    )
    request = type(
        "Request",
        (),
        {
            "request_id": "from-middleware-1",
            "headers": {},
            "META": {"REMOTE_ADDR": "127.0.0.1"},
        },
    )()
    approve_member(actor=admin, user_id=user.id, request=request)
    event = AuditEvent.objects.get(action="member.approved")
    assert event.request_id == "from-middleware-1"


@override_settings(CORS_ALLOWED_ORIGINS=["https://fivefold.netlify.app"])
def test_cors_allows_configured_origin_with_credentials(client):
    response = client.get("/health/", HTTP_ORIGIN="https://fivefold.netlify.app")

    assert response["Access-Control-Allow-Origin"] == "https://fivefold.netlify.app"
    assert response["Access-Control-Allow-Credentials"] == "true"

    preflight = client.options(
        "/api/v1/auth/login/",
        HTTP_ORIGIN="https://fivefold.netlify.app",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
    )
    assert preflight.status_code == 204
    assert "X-CSRFToken" in preflight["Access-Control-Allow-Headers"]


@override_settings(CORS_ALLOWED_ORIGINS=["https://fivefold.netlify.app"])
def test_cors_rejects_unconfigured_origin(client):
    response = client.get("/health/", HTTP_ORIGIN="https://evil.example")

    assert "Access-Control-Allow-Origin" not in response
