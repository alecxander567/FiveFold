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


def test_client_request_email_has_bold_html_sections_and_separators():
    from apps.notifications.services.email_templates import render_email_html

    submitted = queue_email(
        event_key="event:html:submitted:user-1",
        recipient_email="member@example.com",
        template_key="client_request_submitted",
        context={
            "submitted_name": "Jane <b>Prospect</b>",
            "submitted_email": "jane@prospect.test",
            "submitted_phone": "0917-111-2222",
            "template_name": "Website form",
        },
    )
    deliver_email(submitted.id)
    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    html = message.alternatives[0][0]
    assert message.alternatives[0][1] == "text/html"
    assert "New client request" in html
    assert "font-weight:700" in html
    assert "Contact details" in html
    assert "border-bottom:1px solid #e5e0d8" in html
    assert "&lt;b&gt;Prospect&lt;/b&gt;" in html
    assert "Open workspace" in html
    assert 'href="http://localhost:5173/?workspace=1"' in html
    assert "Open workspace: http://localhost:5173/?workspace=1" in message.body

    requirements = queue_email(
        event_key="event:html:requirements:user-1",
        recipient_email="owner@example.com",
        template_key="client_request_requirements",
        context={
            "submitted_name": "Jane Prospect",
            "answers": [
                {"label": "Project Details", "value": "Build a company website"},
                {"label": "Project Requirements", "value": "Responsive Design"},
            ],
        },
    )
    deliver_email(requirements.id)
    html = mail.outbox[1].alternatives[0][0]
    assert "New project requirements" in html
    assert "Project requirements" in html
    assert "font-weight:700" in html
    assert "Project Details" in html
    assert "Build a company website" in html
    assert "border-bottom:1px solid #e5e0d8" in html
    assert render_email_html("task_assigned", {}) is None


def test_client_request_email_omits_phone_when_not_provided():
    from apps.notifications.services.email_templates import render_email, render_email_html

    delivery = queue_email(
        event_key="event:html:no-phone:user-1",
        recipient_email="member@example.com",
        template_key="client_request_submitted",
        context={"submitted_name": "Jane", "submitted_email": "jane@prospect.test"},
    )
    deliver_email(delivery.id)
    message = mail.outbox[0]
    assert "Phone:" not in message.body
    assert "not provided" not in message.body
    html = message.alternatives[0][0]
    assert "Phone" not in html

    for key in ("client_request_submitted", "client_request_requirements"):
        _subject, body = render_email(
            key,
            {"submitted_name": "Jane", "submitted_email": "jane@prospect.test"},
        )
        html_body = render_email_html(
            key,
            {"submitted_name": "Jane", "submitted_email": "jane@prospect.test"},
        )
        assert "Phone:" not in body
        assert "Phone" not in (html_body or "")


def test_failed_delivery_records_error_and_retry_command_sends_once(monkeypatch):
    delivery = queue_email(
        event_key="event:3:user-1",
        recipient_email="member@example.com",
        template_key="client_request_submitted",
        context={"submitted_name": "Jane"},
    )

    def failing_send(*args, **kwargs):
        raise RuntimeError("SMTP unavailable")

    monkeypatch.setattr(
        "apps.notifications.services.email_service._send_local_email",
        failing_send,
    )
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
    assert "font-weight:700" in payload["htmlContent"]
    assert "Contact details" in payload["htmlContent"]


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
