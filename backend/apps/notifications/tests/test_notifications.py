import io
import json
import urllib.error
from datetime import timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.conftest import create_test_user
from apps.notifications.models import EmailDelivery, Notification, NotificationPreference
from apps.notifications.services.email_service import deliver_email, queue_email
from apps.notifications.services.notification_service import (
    create_notification,
    notify_team,
)

pytestmark = pytest.mark.django_db


def test_queue_email_is_idempotent_per_event_key():
    first = queue_email(
        event_key="event:1:user-1",
        recipient_email="member@example.com",
        template_key="client_request_submitted",
        context={"submitted_name": "Jane"},
    )
    second = queue_email(
        event_key="event:1:user-1",
        recipient_email="member@example.com",
        template_key="client_request_submitted",
        context={"submitted_name": "Someone Else"},
    )
    assert first.id == second.id
    assert EmailDelivery.objects.count() == 1
    assert EmailDelivery.objects.get().context_json == {"submitted_name": "Jane"}


def test_deliver_email_sends_once_and_records_success():
    delivery = queue_email(
        event_key="event:2:user-1",
        recipient_email="member@example.com",
        template_key="client_request_submitted",
        context={"submitted_name": "Jane", "submitted_email": "jane@prospect.test"},
    )
    result = deliver_email(delivery.id)

    assert result.status == EmailDelivery.Status.SENT
    assert result.attempt_count == 1
    assert result.sent_at is not None
    assert len(mail.outbox) == 1
    assert "Jane" in mail.outbox[0].subject
    assert mail.outbox[0].to == ["member@example.com"]

    again = deliver_email(delivery.id)
    assert again.status == EmailDelivery.Status.SENT
    assert again.attempt_count == 1
    assert len(mail.outbox) == 1


def test_failed_delivery_records_error_and_retry_command_sends_once(monkeypatch):
    delivery = queue_email(
        event_key="event:3:user-1",
        recipient_email="member@example.com",
        template_key="client_request_submitted",
        context={"submitted_name": "Jane"},
    )

    def failing_send(*args, **kwargs):
        raise RuntimeError("SMTP unavailable")

    monkeypatch.setattr("apps.notifications.services.email_service.send_mail", failing_send)
    failed = deliver_email(delivery.id)
    assert failed.status == EmailDelivery.Status.FAILED
    assert failed.attempt_count == 1
    assert "RuntimeError" in failed.last_error
    assert failed.next_attempt_at is not None
    assert EmailDelivery.objects.count() == 1

    # Make the failed delivery due for retry, then restore sending.
    EmailDelivery.objects.filter(pk=delivery.pk).update(next_attempt_at=timezone.now())
    monkeypatch.undo()
    call_command("retry_email_deliveries")

    delivery.refresh_from_db()
    assert delivery.status == EmailDelivery.Status.SENT
    assert delivery.attempt_count == 2
    assert EmailDelivery.objects.count() == 1
    assert len(mail.outbox) == 1

    # Running the command again does not resend or duplicate records.
    call_command("retry_email_deliveries")
    delivery.refresh_from_db()
    assert delivery.attempt_count == 2
    assert EmailDelivery.objects.count() == 1
    assert len(mail.outbox) == 1


def test_retry_command_skips_future_retry_and_sent_records(monkeypatch):
    sent = queue_email(
        event_key="event:4:user-1",
        recipient_email="sent@example.com",
        template_key="client_request_submitted",
        context={"submitted_name": "Sent"},
    )
    deliver_email(sent.id)

    pending = queue_email(
        event_key="event:5:user-1",
        recipient_email="pending@example.com",
        template_key="client_request_submitted",
        context={"submitted_name": "Pending"},
    )
    EmailDelivery.objects.filter(pk=pending.pk).update(
        status=EmailDelivery.Status.FAILED,
        next_attempt_at=timezone.now() + timedelta(hours=1),
    )
    calls: list[str] = []
    monkeypatch.setattr(
        "apps.notifications.services.email_service.send_mail",
        lambda *args, **kwargs: calls.append("sent"),
    )

    call_command("retry_email_deliveries")
    assert calls == []
    sent.refresh_from_db()
    pending.refresh_from_db()
    assert sent.status == EmailDelivery.Status.SENT
    assert pending.status == EmailDelivery.Status.FAILED


class _FakeBrevoResponse:
    status = 201

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


@override_settings(
    BREVO_API_KEY="test-brevo-key",
    DEFAULT_FROM_EMAIL="sender@example.com",
    EMAIL_FROM_NAME="Project Team",
)
def test_deliver_email_uses_brevo_api_when_key_is_configured(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout=0):
        captured["request"] = request
        captured["timeout"] = timeout
        return _FakeBrevoResponse()

    monkeypatch.setattr(
        "apps.notifications.services.brevo_email_adapter.urllib.request.urlopen",
        fake_urlopen,
    )
    delivery = queue_email(
        event_key="event:brevo:user-1",
        recipient_email="owner@example.com",
        template_key="client_request_submitted",
        context={"submitted_name": "Jane", "submitted_email": "jane@prospect.test"},
    )
    result = deliver_email(delivery.id)

    assert result.status == EmailDelivery.Status.SENT
    assert mail.outbox == []
    request = captured["request"]
    assert request.full_url == "https://api.brevo.com/v3/smtp/email"
    assert request.get_header("Api-key") == "test-brevo-key"
    payload = json.loads(request.data.decode("utf-8"))
    assert payload["sender"] == {"email": "sender@example.com", "name": "Project Team"}
    assert payload["to"] == [{"email": "owner@example.com"}]
    assert "Jane" in payload["subject"]
    assert payload["textContent"]


@override_settings(BREVO_API_KEY="secret-brevo-key", DEFAULT_FROM_EMAIL="sender@example.com")
def test_brevo_failure_marks_delivery_failed_without_leaking_key(monkeypatch):
    def failing_urlopen(request, timeout=0):
        error = urllib.error.HTTPError(
            request.full_url,
            401,
            "Unauthorized",
            {},
            io.BytesIO(b'{"message":"Key not found"}'),
        )
        raise error

    monkeypatch.setattr(
        "apps.notifications.services.brevo_email_adapter.urllib.request.urlopen",
        failing_urlopen,
    )
    delivery = queue_email(
        event_key="event:brevo-fail:user-1",
        recipient_email="owner@example.com",
        template_key="client_request_submitted",
        context={"submitted_name": "Jane"},
    )
    result = deliver_email(delivery.id)

    assert result.status == EmailDelivery.Status.FAILED
    assert result.attempt_count == 1
    assert "Brevo returned HTTP 401" in result.last_error
    assert "secret-brevo-key" not in result.last_error
    assert result.next_attempt_at is not None


def test_notify_team_creates_one_delivery_per_active_member():
    admin = create_test_user("admin@example.com", role=User.Role.ADMIN)
    member = create_test_user("member@example.com")
    co_admin = create_test_user("coadmin@example.com", role=User.Role.CO_ADMIN)
    create_test_user("inactive@example.com", is_active=False)

    notifications = notify_team(
        event_type="client_request.submitted",
        title="New request",
        body="Body",
        target_type="client_request_submission",
        target_id="sub-1",
        email_template_key="client_request_submitted",
        email_context={"submitted_name": "Jane"},
    )
    assert len(notifications) == 3
    assert set(Notification.objects.values_list("recipient_id", flat=True)) == {
        admin.id,
        member.id,
        co_admin.id,
    }
    assert EmailDelivery.objects.count() == 3
    event_keys = set(EmailDelivery.objects.values_list("event_key", flat=True))
    assert len(event_keys) == 3


def test_notification_list_and_mark_read_are_recipient_scoped():
    owner = create_test_user("owner@example.com")
    other = create_test_user("other@example.com")
    own = create_notification(
        recipient=owner,
        event_type="client_request.submitted",
        title="Own notification",
        body="Hello",
    )
    other_notification = create_notification(
        recipient=other,
        event_type="client_request.submitted",
        title="Other notification",
    )

    client = APIClient()
    client.force_authenticate(user=owner)
    listing = client.get("/api/v1/notifications/")
    assert listing.status_code == 200
    assert listing.json()["count"] == 1
    assert listing.json()["results"][0]["id"] == str(own.id)

    read = client.post(f"/api/v1/notifications/{own.id}/read/")
    assert read.status_code == 200
    assert read.json()["read_at"] is not None
    own.refresh_from_db()
    assert own.read_at is not None

    denied = client.post(f"/api/v1/notifications/{other_notification.id}/read/")
    assert denied.status_code == 404
    other_notification.refresh_from_db()
    assert other_notification.read_at is None

    unread = client.get("/api/v1/notifications/?unread=true")
    assert unread.json()["count"] == 0


def test_pending_user_cannot_list_notifications():
    from apps.accounts.models import MemberProfile

    pending = create_test_user(
        "pending@example.com",
        approval_status=MemberProfile.ApprovalStatus.PENDING,
    )
    client = APIClient()
    client.force_authenticate(user=pending)
    assert client.get("/api/v1/notifications/").status_code == 403


def test_notification_preference_is_unique_per_user_and_event():
    from django.db import IntegrityError

    user = create_test_user("prefs@example.com")
    NotificationPreference.objects.create(user=user, event_type="client_request.submitted")
    with pytest.raises(IntegrityError):
        NotificationPreference.objects.create(user=user, event_type="client_request.submitted")
