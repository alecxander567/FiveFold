from datetime import datetime, timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import MemberProfile, User
from apps.accounts.tests.conftest import PASSWORD, create_test_user
from apps.audit.models import AuditEvent
from apps.clients.models import Client
from apps.notifications.models import EmailDelivery, Notification, NotificationPreference
from apps.notifications.services.email_service import deliver_email
from apps.projects.models import Project, ProjectMember
from apps.projects.services.project_service import update_project
from apps.tasks.models import Task
from apps.workspace.models import CalendarEvent
from apps.workspace.services import MANILA, notify_audience, project_audience

pytestmark = pytest.mark.django_db


@pytest.fixture
def setup_workspace():
    admin = create_test_user("workspace-admin@example.test", role=User.Role.ADMIN)
    coadmin = create_test_user("workspace-coadmin@example.test", role=User.Role.CO_ADMIN)
    lead = create_test_user("workspace-lead@example.test")
    member = create_test_user("workspace-member@example.test")
    outsider = create_test_user("workspace-other@example.test")
    pending = create_test_user(
        "workspace-pending@example.test", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    client = Client.objects.create(name="Workspace client")
    project = Project.objects.create(client=client, name="Visible project", project_lead=lead)
    hidden = Project.objects.create(client=client, name="Private project", project_lead=outsider)
    ProjectMember.objects.create(project=project, user=member)
    task = Task.objects.create(
        project=project,
        title="Visible task",
        assignee=member,
        due_date=timezone.localdate() + timedelta(days=1),
    )
    Task.objects.create(project=hidden, title="Private task", due_date=timezone.localdate())
    return admin, coadmin, lead, member, outsider, pending, project, hidden, task


def client_for(user):
    api = APIClient()
    api.force_authenticate(user=user)
    return api


def event_payload(project=None, **overrides):
    return {
        "title": "Delivery demo",
        "details": "Test event",
        "project": str(project.id) if project else None,
        "starts_at": "2026-12-30T15:00:00+08:00",
        "ends_at": "2026-12-30T16:00:00+08:00",
        "all_day": False,
        **overrides,
    }


def test_calendar_roles_and_visibility(setup_workspace):
    admin, coadmin, lead, member, outsider, pending, project, hidden, _task = setup_workspace
    for actor in (admin, coadmin):
        assert (
            client_for(actor).post("/api/v1/calendar/", event_payload(), format="json").status_code
            == 201
        )
    assert (
        client_for(lead)
        .post("/api/v1/calendar/", event_payload(project), format="json")
        .status_code
        == 201
    )
    assert (
        client_for(lead).post("/api/v1/calendar/", event_payload(), format="json").status_code
        == 403
    )
    assert (
        client_for(lead).post("/api/v1/calendar/", event_payload(hidden), format="json").status_code
        == 403
    )
    assert (
        client_for(member)
        .post("/api/v1/calendar/", event_payload(project), format="json")
        .status_code
        == 403
    )
    assert client_for(pending).get("/api/v1/calendar/").status_code == 403
    listing = client_for(outsider).get("/api/v1/calendar/?start=2026-12-01&end=2026-12-31").json()
    assert len([row for row in listing["items"] if row["source"] == "event"]) == 2
    event = CalendarEvent.objects.get(project=project)
    assert (
        client_for(member)
        .patch(f"/api/v1/calendar/{event.id}/", {"cancelled": True}, format="json")
        .status_code
        == 403
    )
    assert (
        client_for(coadmin)
        .patch(f"/api/v1/calendar/{event.id}/", {"cancelled": True}, format="json")
        .status_code
        == 200
    )


def test_event_notifications_repeat_without_retry_duplicates(setup_workspace):
    admin, _coadmin, lead, member, outsider, _pending, project, _hidden, _task = setup_workspace
    NotificationPreference.objects.create(
        user=member, event_type="calendar.created", in_app_enabled=False, email_enabled=False
    )
    api = client_for(lead)
    response = api.post("/api/v1/calendar/", event_payload(project), format="json")
    assert response.status_code == 201, response.content
    event_id = response.json()["id"]
    assert set(
        Notification.objects.filter(target_id=event_id).values_list("recipient_id", flat=True)
    ) == {member.id, lead.id}
    assert not EmailDelivery.objects.filter(recipient_email=member.email).exists()
    assert not Notification.objects.filter(recipient__in=[admin, outsider]).exists()
    for hour in (17, 18):
        patch = {
            "starts_at": f"2026-12-30T{hour}:00:00+08:00",
            "ends_at": f"2026-12-30T{hour + 1}:00:00+08:00",
        }
        assert api.patch(f"/api/v1/calendar/{event_id}/", patch, format="json").status_code == 200
        # Retrying an identical update is a no-op.
        assert api.patch(f"/api/v1/calendar/{event_id}/", patch, format="json").status_code == 200
    assert (
        Notification.objects.filter(recipient=member, event_type="calendar.rescheduled").count()
        == 2
    )
    assert (
        api.patch(f"/api/v1/calendar/{event_id}/", {"cancelled": True}, format="json").status_code
        == 200
    )
    assert (
        Notification.objects.filter(recipient=member, event_type="calendar.cancelled").count() == 1
    )
    assert (
        api.patch(f"/api/v1/calendar/{event_id}/", {"cancelled": False}, format="json").status_code
        == 400
    )


def test_calendar_validation_dates_and_source_updates(setup_workspace):
    _admin, _coadmin, lead, member, _other, _pending, project, _hidden, task = setup_workspace
    api = client_for(lead)
    assert (
        api.post(
            "/api/v1/calendar/",
            event_payload(project, ends_at="2026-12-30T14:00:00+08:00"),
            format="json",
        ).status_code
        == 400
    )
    assert (
        api.post(
            "/api/v1/calendar/", event_payload(project, all_day=True), format="json"
        ).status_code
        == 400
    )
    assert (
        api.post(
            "/api/v1/calendar/",
            event_payload(
                project,
                all_day=True,
                starts_at="2026-12-30T00:00:00+08:00",
                ends_at="2026-12-31T00:00:00+08:00",
            ),
            format="json",
        ).status_code
        == 201
    )
    assert api.get("/api/v1/calendar/?start=2026-01-01&end=2027-01-01").status_code == 400
    assert api.get("/api/v1/calendar/?start=bad&end=2026-01-01").status_code == 400
    assert api.get("/api/v1/calendar/not-an-id/").status_code == 404
    task.due_date = datetime(2026, 12, 31, tzinfo=MANILA).date()
    task.save(update_fields=["due_date"])
    rows = (
        client_for(member).get("/api/v1/calendar/?start=2026-12-31&end=2026-12-31").json()["items"]
    )
    assert any(row["id"] == f"task:{task.id}" and row["start"] == "2026-12-31" for row in rows)
    assert not any(row["source"] == "event" for row in rows)


def test_revoked_membership_denies_all_task_paths(setup_workspace):
    _admin, _coadmin, lead, member, _other, _pending, project, _hidden, task = setup_workspace
    membership = ProjectMember.objects.get(project=project, user=member)
    membership.left_at = timezone.now()
    membership.save(update_fields=["left_at"])
    api = client_for(member)
    assert api.get("/api/v1/tasks/").json()["count"] == 0
    assert api.get(f"/api/v1/tasks/{task.id}/").status_code == 403
    assert (
        api.post(
            f"/api/v1/tasks/{task.id}/status/", {"status": "in_progress"}, format="json"
        ).status_code
        == 403
    )
    assert (
        api.post(
            f"/api/v1/tasks/{task.id}/completions/", {"documentation": "Done"}, format="json"
        ).status_code
        == 403
    )
    assert api.get("/api/v1/tasks/unseen/").json()["count"] == 0
    assert api.get("/api/v1/workspace/overview/").json()["project_count"] == 0
    assert client_for(lead).get("/api/v1/workspace/overview/").json()["task_count"] == 1


def test_project_delivery_changes_audience_and_repeat_keys(setup_workspace):
    _admin, _coadmin, lead, member, outsider, _pending, project, _hidden, _task = setup_workspace
    update_project(actor=lead, project_id=project.id, data={"description": "Typo fixed"})
    assert not Notification.objects.exists()
    today = timezone.localdate()
    for days in (5, 6):
        update_project(
            actor=lead,
            project_id=project.id,
            data={"target_end_date": today + timedelta(days=days)},
        )
    assert (
        Notification.objects.filter(recipient=member, event_type="project.schedule_changed").count()
        == 2
    )
    assert not Notification.objects.filter(recipient=outsider).exists()
    count = Notification.objects.count()
    kwargs = {
        "audience": project_audience(project),
        "occurrence": "retry-test",
        "event_type": "project.schedule_changed",
        "title": "Schedule",
        "body": "Updated",
        "project": project,
        "target_id": project.id,
    }
    notify_audience(**kwargs)
    notify_audience(**kwargs)
    assert Notification.objects.count() == count + 2
    feed = client_for(member).get("/api/v1/workspace/overview/").json()
    assert feed["task_statistics"]["todo"] == 1
    assert len(feed["activity"]) == 3
    assert all(row["project_name"] == project.name for row in feed["activity"])


def test_queued_email_rechecks_access_and_preferences(setup_workspace):
    _admin, _coadmin, lead, member, _other, _pending, project, _hidden, _task = setup_workspace
    client_for(lead).post("/api/v1/calendar/", event_payload(project), format="json")
    delivery = EmailDelivery.objects.get(recipient_email=member.email)
    membership = ProjectMember.objects.get(project=project, user=member)
    membership.left_at = timezone.now()
    membership.save(update_fields=["left_at"])
    assert deliver_email(delivery.id).status == "cancelled"
    assert not mail.outbox
    assert deliver_email(delivery.id).status == "cancelled"


def test_reminders_email_disabled_still_once_in_app(setup_workspace):
    _admin, _coadmin, _lead, member, _other, _pending, _project, _hidden, task = setup_workspace
    NotificationPreference.objects.create(
        user=member, event_type="task.due_soon", email_enabled=False, in_app_enabled=False
    )
    call_command("send_due_date_reminders")
    call_command("send_due_date_reminders")
    assert (
        Notification.objects.filter(
            recipient=member, target_id=str(task.id), event_type="task.due_soon"
        ).count()
        == 1
    )
    assert not EmailDelivery.objects.filter(recipient_email=member.email).exists()


def test_password_change_preserves_session_and_hides_passwords(setup_workspace):
    _admin, _coadmin, _lead, member, _other, _pending, _project, _hidden, _task = setup_workspace
    api = APIClient()
    assert (
        api.post(
            "/api/v1/auth/login/", {"email": member.email, "password": PASSWORD}, format="json"
        ).status_code
        == 200
    )
    new_password = "New-Workspace-Pass-482!"
    payload = {
        "current_password": "wrong",
        "password": new_password,
        "confirm_password": new_password,
    }
    assert api.post("/api/v1/auth/password-change/", payload, format="json").status_code == 400
    payload["current_password"] = PASSWORD
    assert api.post("/api/v1/auth/password-change/", payload, format="json").status_code == 200
    assert api.get("/api/v1/auth/me/").status_code == 200
    member.refresh_from_db()
    assert member.check_password(new_password)
    audit = AuditEvent.objects.get(action="account.password_changed")
    assert new_password not in str(audit.__dict__)
    assert PASSWORD not in str(audit.__dict__)


def test_profile_fields_and_approval_gate(setup_workspace):
    _admin, _coadmin, _lead, member, _other, pending, _project, _hidden, _task = setup_workspace
    response = client_for(member).patch(
        "/api/v1/members/me/",
        {"display_name": "New name", "availability_status": "busy", "role": "admin"},
        format="json",
    )
    assert response.status_code == 200
    assert response.json()["role"] == "member"
    assert response.json()["profile"]["display_name"] == "New name"
    assert (
        client_for(pending).post("/api/v1/auth/password-change/", {}, format="json").status_code
        == 403
    )


def test_lead_statistics_count_tasks_once_with_multiple_members(setup_workspace):
    _admin, _coadmin, lead, _member, other, _pending, project, _hidden, _task = setup_workspace
    ProjectMember.objects.create(project=project, user=other)
    feed = client_for(lead).get("/api/v1/workspace/overview/").json()
    assert feed["task_count"] == 1
    assert feed["task_statistics"] == {"todo": 1}


def test_queued_reminder_cancelled_after_task_enters_review(setup_workspace):
    _admin, _coadmin, _lead, member, _other, _pending, _project, _hidden, task = setup_workspace
    call_command("send_due_date_reminders")
    delivery = EmailDelivery.objects.get(recipient_email=member.email)
    task.status = Task.Status.IN_REVIEW
    task.save(update_fields=["status"])
    assert deliver_email(delivery.id).status == "cancelled"
    assert not mail.outbox


def test_task_assignment_requires_project_access(setup_workspace):
    admin, _coadmin, lead, member, outsider, _pending, project, _hidden, task = setup_workspace
    api = client_for(admin)
    assignment = {"project": str(project.id), "assignee": str(outsider.id)}

    assert (
        api.post("/api/v1/tasks/", {**assignment, "title": "New task"}, format="json").status_code
        == 400
    )
    assert (
        api.patch(
            f"/api/v1/tasks/{task.id}/", {"assignee": str(outsider.id)}, format="json"
        ).status_code
        == 400
    )
    bulk = api.post(
        "/api/v1/tasks/bulk/",
        {**assignment, "items": [{"title": "Checklist task"}]},
        format="json",
    )
    assert bulk.status_code == 400
    assert not Task.objects.filter(title__in=["New task", "Checklist task"]).exists()
    task.refresh_from_db()
    assert task.assignee == member
    assert (
        api.patch(
            f"/api/v1/tasks/{task.id}/", {"assignee": str(lead.id)}, format="json"
        ).status_code
        == 200
    )


def test_calendar_feed_orders_dates_and_timed_events_in_manila(setup_workspace):
    admin, _coadmin, _lead, _member, _outsider, _pending, project, _hidden, _task = setup_workspace
    project.start_date = datetime(2026, 12, 30).date()
    project.save(update_fields=["start_date"])
    api = client_for(admin)
    response = api.post(
        "/api/v1/calendar/",
        event_payload(
            title="Early meeting",
            starts_at="2026-12-30T01:00:00+08:00",
            ends_at="2026-12-30T02:00:00+08:00",
        ),
        format="json",
    )
    assert response.status_code == 201
    listing = api.get("/api/v1/calendar/?start=2026-12-30&end=2026-12-30").json()
    relevant = [
        item["source"] for item in listing["items"] if item["source"] in {"project-start", "event"}
    ]
    assert relevant == ["project-start", "event"]
