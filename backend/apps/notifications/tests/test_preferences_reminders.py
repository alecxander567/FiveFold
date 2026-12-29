from datetime import timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.conftest import create_test_user
from apps.notifications.models import EmailDelivery, Notification, NotificationPreference
from apps.notifications.services.email_service import deliver_email
from apps.notifications.services.email_templates import render_email
from apps.notifications.services.notification_service import notify_team, notify_user
from apps.notifications.services.preference_service import (
    PREFERENCE_EVENT_TYPES,
    get_user_preferences,
    update_user_preference,
)
from apps.tasks.models import Task

pytestmark = pytest.mark.django_db


def test_notification_preferences_default_enabled_and_update():
    user = create_test_user("prefs@example.com")
    preferences = get_user_preferences(user=user)
    assert [row["event_type"] for row in preferences] == list(PREFERENCE_EVENT_TYPES)
    assert all(row["in_app_enabled"] and row["email_enabled"] for row in preferences)

    updated = update_user_preference(
        user=user,
        event_type="task.assigned",
        email_enabled=False,
    )
    assert updated.email_enabled is False
    assert updated.in_app_enabled is True
    stored = NotificationPreference.objects.get(user=user, event_type="task.assigned")
    assert stored.email_enabled is False


def test_notification_preferences_api():
    user = create_test_user("api-prefs@example.com")
    client = APIClient()
    client.force_authenticate(user=user)

    listing = client.get("/api/v1/notifications/preferences/")
    assert listing.status_code == 200
    assert len(listing.json()) == len(PREFERENCE_EVENT_TYPES)

    patched = client.patch(
        "/api/v1/notifications/preferences/task.completion_declined/",
        {"in_app_enabled": False},
        format="json",
    )
    assert patched.status_code == 200
    assert patched.json()["in_app_enabled"] is True
    assert patched.json()["email_enabled"] is True

    unknown = client.patch(
        "/api/v1/notifications/preferences/not.a.real.event/",
        {"in_app_enabled": True},
        format="json",
    )
    assert unknown.status_code == 400

    empty = client.patch(
        "/api/v1/notifications/preferences/task.assigned/",
        {},
        format="json",
    )
    assert empty.status_code == 400


def test_notify_user_respects_preferences():
    user = create_test_user("quiet@example.com")
    update_user_preference(
        user=user,
        event_type="task.assigned",
        in_app_enabled=False,
        email_enabled=False,
    )
    result = notify_user(
        recipient=user,
        event_type="task.assigned",
        title="Task assigned",
        target_type="task",
        target_id="task-1",
        email_template_key="task_assigned",
        email_context={"task_title": "Task", "project_name": "Project"},
    )
    assert result is not None
    assert Notification.objects.filter(recipient=user).count() == 1
    assert EmailDelivery.objects.filter(recipient_email=user.email).count() == 0

    update_user_preference(
        user=user,
        event_type="task.assigned",
        in_app_enabled=True,
        email_enabled=True,
    )
    created = notify_user(
        recipient=user,
        event_type="task.assigned",
        title="Task assigned",
        target_type="task",
        target_id="task-1",
        email_template_key="task_assigned",
        email_context={"task_title": "Task", "project_name": "Project"},
    )
    assert created is not None
    assert EmailDelivery.objects.filter(recipient_email=user.email).count() == 1


def test_mandatory_team_notification_ignores_preferences():
    admin = create_test_user("admin-mandatory@example.com", role=User.Role.ADMIN)
    member = create_test_user("member-mandatory@example.com")
    NotificationPreference.objects.update_or_create(
        user=member,
        event_type="client_request.submitted",
        defaults={"in_app_enabled": False, "email_enabled": False},
    )
    notifications = notify_team(
        event_type="client_request.submitted",
        title="New client request",
        body="Body",
        target_type="client_request_submission",
        target_id="sub-123",
        email_template_key="client_request_submitted",
        email_context={"submitted_name": "Jane"},
    )
    assert len(notifications) == 2
    assert Notification.objects.filter(recipient=member).count() == 1
    assert EmailDelivery.objects.filter(recipient_email=member.email).count() == 1
    assert Notification.objects.filter(recipient=admin).count() == 1


def test_mark_all_notifications_read_endpoint():
    user = create_test_user("reader@example.com")
    Notification.objects.create(recipient=user, event_type="task.assigned", title="One")
    Notification.objects.create(recipient=user, event_type="task.assigned", title="Two")
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.post("/api/v1/notifications/read-all/")
    assert response.status_code == 200
    assert response.json()["updated"] == 2
    assert client.get("/api/v1/notifications/?unread=true").json()["count"] == 0


def _make_task(actor, project, assignee, *, due_date, status=Task.Status.TODO, title="Task"):
    return Task.objects.create(
        project=project,
        title=title,
        assignee=assignee,
        due_date=due_date,
        status=status,
        created_by=actor,
    )


@pytest.fixture
def reminder_setup(db):
    admin = create_test_user("reminder-admin@example.com", role=User.Role.ADMIN)
    member = create_test_user("reminder-member@example.com")
    other = create_test_user("reminder-other@example.com")
    from apps.clients.services.client_service import create_client
    from apps.projects.services.project_service import create_project

    client_record = create_client(
        actor=admin,
        data={"name": "Reminder Client", "primary_email": "reminder@client.test"},
    )
    project = create_project(
        actor=admin,
        data={"client": client_record, "name": "Reminder Project"},
    )
    from apps.projects.models import ProjectMember

    ProjectMember.objects.create(project=project, user=member)
    ProjectMember.objects.create(project=project, user=other)
    return admin, member, other, project


def test_send_due_date_reminders_queues_once_per_task_and_due_date(reminder_setup):
    admin, member, _other, project = reminder_setup
    today = timezone.localdate()
    due_soon = _make_task(
        admin,
        project,
        member,
        due_date=today + timedelta(days=1),
        title="Due soon task",
    )
    overdue = _make_task(
        admin,
        project,
        member,
        due_date=today - timedelta(days=2),
        title="Overdue task",
    )
    done = _make_task(
        admin,
        project,
        member,
        due_date=today,
        status=Task.Status.DONE,
        title="Done task",
    )
    far = _make_task(
        admin,
        project,
        member,
        due_date=today + timedelta(days=30),
        title="Far task",
    )

    call_command("send_due_date_reminders", "--date", today.isoformat())

    assert (
        Notification.objects.filter(
            recipient=member,
            event_type="task.due_soon",
            target_id=str(due_soon.id),
        ).count()
        == 1
    )
    assert (
        Notification.objects.filter(
            recipient=member,
            event_type="task.overdue",
            target_id=str(overdue.id),
        ).count()
        == 1
    )
    assert Notification.objects.filter(target_id=str(done.id)).count() == 0
    assert Notification.objects.filter(target_id=str(far.id)).count() == 0
    assert EmailDelivery.objects.filter(template_key="task_due_soon").count() == 1
    assert EmailDelivery.objects.filter(template_key="task_overdue").count() == 1

    # Running the command again does not duplicate reminders or deliveries.
    call_command("send_due_date_reminders", "--date", today.isoformat())
    assert Notification.objects.filter(recipient=member).count() == 2
    assert EmailDelivery.objects.count() == 2
    for delivery in EmailDelivery.objects.all():
        sent = deliver_email(delivery.id)
        assert sent.status == EmailDelivery.Status.SENT
    # Delivering an already-sent reminder again does not send a second email.
    for delivery in EmailDelivery.objects.all():
        deliver_email(delivery.id)
    assert len(mail.outbox) == 2


def test_due_soon_reminder_respects_preferences(reminder_setup):
    admin, member, _other, project = reminder_setup
    today = timezone.localdate()
    update_user_preference(
        user=member,
        event_type="task.due_soon",
        in_app_enabled=False,
        email_enabled=False,
    )
    _make_task(
        admin,
        project,
        member,
        due_date=today,
        title="Muted due soon task",
    )
    call_command("send_due_date_reminders", "--date", today.isoformat())
    assert Notification.objects.filter(recipient=member).count() == 1
    assert EmailDelivery.objects.count() == 0


@pytest.mark.parametrize(
    "template_key",
    [
        "task_assigned",
        "task_reassigned",
        "task_completion_approved",
        "task_completion_declined",
        "task_due_soon",
        "task_overdue",
    ],
)
def test_task_email_templates_render(template_key):
    subject, body = render_email(
        template_key,
        {
            "task_title": "Build homepage",
            "project_name": "Acme Website",
            "due_date": "2026-12-31",
            "review_notes": "Add detail.",
        },
    )
    assert subject
    assert "Build homepage" in body
