from datetime import date, timedelta

import pytest

from apps.client_requests.models import RequestTemplate
from apps.client_requests.selectors.form_selectors import get_latest_version
from apps.client_requests.services.link_service import create_form_link
from apps.client_requests.services.submission_service import (
    accept_submission,
    submit_request_form,
)
from apps.notifications.models import EmailDelivery, Notification
from apps.projects.models import Milestone, Project, ProjectMember
from apps.projects.services.project_service import (
    add_project_member,
    archive_project,
    assert_can_view_project,
    create_milestone,
    create_project,
    delete_milestone,
    remove_project_member,
    restore_project,
    transition_project_status,
    update_milestone,
    update_project,
)
from common.exceptions import (
    ConflictError,
    DomainError,
    PermissionDeniedError,
)

pytestmark = pytest.mark.django_db


# --- Permissions and visibility -----------------------------------------------------


def test_member_cannot_create_project(member_user, client_record):
    with pytest.raises(PermissionDeniedError):
        create_project(
            actor=member_user,
            data={"client": client_record, "name": "Nope"},
        )


def test_project_defaults_lead_to_creating_admin(admin_user, client_record):
    project = create_project(
        actor=admin_user,
        data={"client": client_record, "name": "Default Lead Project"},
    )
    assert project.project_lead_id == admin_user.id
    assert ProjectMember.objects.filter(
        project=project,
        user=admin_user,
        project_role="lead",
    ).exists()


def test_project_lead_can_manage_only_led_projects(
    admin_user, member_user, other_member_user, project
):
    lead_update = update_project(
        actor=admin_user,
        project_id=project.id,
        data={"project_lead": member_user},
    )
    assert lead_update.project_lead_id == member_user.id
    assert ProjectMember.objects.filter(
        project=project,
        user=member_user,
        project_role="lead",
    ).exists()

    updated = update_project(
        actor=member_user,
        project_id=project.id,
        data={"summary": "Updated by lead"},
    )
    assert updated.summary == "Updated by lead"

    with pytest.raises(PermissionDeniedError):
        update_project(
            actor=other_member_user,
            project_id=project.id,
            data={"summary": "Not allowed"},
        )


def test_member_sees_only_member_or_led_projects(
    admin_user, member_user, other_member_user, project, client_record
):
    other_project = create_project(
        actor=admin_user,
        data={"client": client_record, "name": "Hidden Project"},
    )
    add_project_member(
        actor=admin_user,
        project_id=project.id,
        user=member_user,
        project_role="developer",
    )

    client = __import__("rest_framework.test", fromlist=["APIClient"]).APIClient()
    client.force_authenticate(user=member_user)
    response = client.get("/api/v1/projects/")
    assert response.status_code == 200
    ids = {row["id"] for row in response.json()["results"]}
    assert ids == {str(project.id)}
    assert client.get(f"/api/v1/projects/{other_project.id}/").status_code == 403
    assert client.get(f"/api/v1/projects/{project.id}/").status_code == 200

    client.force_authenticate(user=admin_user)
    assert client.get("/api/v1/projects/").json()["count"] == 2

    with pytest.raises(PermissionDeniedError):
        assert_can_view_project(other_member_user, project)


# --- Validation and status transitions ----------------------------------------------


def test_project_date_range_validation(admin_user, client_record):
    today = date.today()
    with pytest.raises(DomainError):
        create_project(
            actor=admin_user,
            data={
                "client": client_record,
                "name": "Bad Dates",
                "start_date": today + timedelta(days=10),
                "target_end_date": today,
            },
        )
    with pytest.raises(DomainError):
        create_project(
            actor=admin_user,
            data={"client": client_record, "name": "Bad Status", "status": "completed"},
        )


def test_status_transitions_and_admin_only_terminal_statuses(admin_user, member_user, project):
    with pytest.raises(DomainError):
        transition_project_status(
            actor=admin_user,
            project_id=project.id,
            new_status=Project.Status.IN_PROGRESS,
        )

    update_project(
        actor=admin_user,
        project_id=project.id,
        data={"project_lead": member_user},
    )
    planning = transition_project_status(
        actor=member_user,
        project_id=project.id,
        new_status=Project.Status.PLANNING,
    )
    assert planning.status == Project.Status.PLANNING
    in_progress = transition_project_status(
        actor=member_user,
        project_id=project.id,
        new_status=Project.Status.IN_PROGRESS,
    )
    assert in_progress.actual_start_at is not None
    assert (
        transition_project_status(
            actor=member_user,
            project_id=project.id,
            new_status=Project.Status.REVIEW,
        ).status
        == Project.Status.REVIEW
    )

    with pytest.raises(PermissionDeniedError):
        transition_project_status(
            actor=member_user,
            project_id=project.id,
            new_status=Project.Status.COMPLETED,
        )

    completed = transition_project_status(
        actor=admin_user,
        project_id=project.id,
        new_status=Project.Status.COMPLETED,
    )
    assert completed.completed_at is not None

    with pytest.raises(DomainError):
        transition_project_status(
            actor=admin_user,
            project_id=project.id,
            new_status=Project.Status.IN_PROGRESS,
        )


def test_archive_and_restore_project(admin_user, member_user, project):
    with pytest.raises(PermissionDeniedError):
        archive_project(actor=member_user, project_id=project.id)

    archived = archive_project(actor=admin_user, project_id=project.id)
    assert archived.status == Project.Status.ARCHIVED
    restored = restore_project(actor=admin_user, project_id=project.id)
    assert restored.status == Project.Status.DRAFT
    with pytest.raises(DomainError):
        restore_project(actor=admin_user, project_id=project.id)


# --- Members and milestones ---------------------------------------------------------


def test_member_membership_unique_notifies_and_audits(admin_user, member_user, project):
    membership = add_project_member(
        actor=admin_user,
        project_id=project.id,
        user=member_user,
        project_role="developer",
    )
    assert membership.project_role == "developer"
    assert ProjectMember.objects.filter(project=project, user=member_user).count() == 1
    assert Notification.objects.filter(
        recipient=member_user,
        event_type="project.member_added",
    ).exists()
    assert EmailDelivery.objects.filter(recipient_email=member_user.email).exists()

    again = add_project_member(
        actor=admin_user,
        project_id=project.id,
        user=member_user,
        project_role="developer",
    )
    assert again.id == membership.id
    assert ProjectMember.objects.filter(project=project, user=member_user).count() == 1
    assert ProjectMember.objects.filter(project=project).count() == 2
    assert project.activities.filter(action="project.member_added").exists()

    removed = remove_project_member(
        actor=admin_user,
        project_id=project.id,
        user_id=member_user.id,
    )
    assert removed.left_at is not None


def test_cannot_remove_project_lead(admin_user, member_user, project):
    update_project(
        actor=admin_user,
        project_id=project.id,
        data={"project_lead": member_user},
    )
    with pytest.raises(DomainError):
        remove_project_member(
            actor=admin_user,
            project_id=project.id,
            user_id=member_user.id,
        )


def test_milestone_crud_and_permissions(admin_user, member_user, project):
    with pytest.raises(PermissionDeniedError):
        create_milestone(
            actor=member_user,
            project_id=project.id,
            data={"title": "Nope"},
        )

    milestone = create_milestone(
        actor=admin_user,
        project_id=project.id,
        data={"title": "Design sign-off", "due_date": date.today() + timedelta(days=7)},
    )
    assert Milestone.objects.filter(project=project).count() == 1
    updated = update_milestone(
        actor=admin_user,
        project_id=project.id,
        milestone_id=milestone.id,
        data={"status": Milestone.Status.COMPLETED},
    )
    assert updated.status == Milestone.Status.COMPLETED
    with pytest.raises(DomainError):
        update_milestone(
            actor=admin_user,
            project_id=project.id,
            milestone_id=milestone.id,
            data={"status": "bogus"},
        )
    delete_milestone(
        actor=admin_user,
        project_id=project.id,
        milestone_id=milestone.id,
    )
    assert Milestone.objects.filter(project=project).count() == 0


# --- Conversion from accepted submissions -------------------------------------------


def _accepted_submission(admin_user):
    template = RequestTemplate.objects.get(is_default=True)
    version = get_latest_version(template.id)
    _link, token = create_form_link(actor=admin_user, template_version=version)
    submission = submit_request_form(
        raw_token=token,
        submitted_name="Jane Prospect",
        submitted_email="jane@prospect.test",
        submitted_phone="0917-111-2222",
        answers={
            "project_type": "website",
            "project_details": "Build a marketing website.",
            "estimated_budget": "25k_50k",
            "timeline_start": "2026-01-10",
            "timeline_end": "2026-02-20",
        },
    )
    return accept_submission(actor=admin_user, submission_id=submission.id)


def test_convert_accepted_submission_to_project_once(admin_user, member_user):
    from apps.projects.services.project_service import convert_submission_to_project

    submission = _accepted_submission(admin_user)
    with pytest.raises(PermissionDeniedError):
        convert_submission_to_project(
            actor=member_user,
            submission_id=submission.id,
        )

    project = convert_submission_to_project(
        actor=admin_user,
        submission_id=submission.id,
    )
    assert project.client_id == submission.client_id
    assert project.source_submission_id == submission.id
    assert project.name.startswith("Jane Prospect")
    assert project.description == "Build a marketing website."
    assert project.start_date == date(2026, 1, 10)
    assert project.target_end_date == date(2026, 2, 20)
    assert project.status == Project.Status.DRAFT
    assert Project.objects.count() == 1

    submission.refresh_from_db()
    assert submission.status == "converted"
    assert submission.converted_project.id == project.id

    with pytest.raises(ConflictError):
        convert_submission_to_project(
            actor=admin_user,
            submission_id=submission.id,
        )
    assert Project.objects.count() == 1


def test_convert_rejects_unaccepted_submission(admin_user):
    from apps.projects.services.project_service import convert_submission_to_project

    template = RequestTemplate.objects.get(is_default=True)
    version = get_latest_version(template.id)
    _link, token = create_form_link(actor=admin_user, template_version=version)
    submission = submit_request_form(
        raw_token=token,
        submitted_name="Unaccepted",
        submitted_email="unaccepted@prospect.test",
        answers={
            "project_type": "website",
            "project_details": "No acceptance yet.",
        },
    )
    with pytest.raises(DomainError):
        convert_submission_to_project(actor=admin_user, submission_id=submission.id)


# --- Projects API -------------------------------------------------------------------


def test_project_api_create_permissions_and_lead_update(
    api_client, admin_user, member_user, client_record
):
    api_client.force_authenticate(user=member_user)
    denied = api_client.post(
        "/api/v1/projects/",
        {"client": str(client_record.id), "name": "Nope"},
        format="json",
    )
    assert denied.status_code == 403

    api_client.force_authenticate(user=admin_user)
    created = api_client.post(
        "/api/v1/projects/",
        {
            "client": str(client_record.id),
            "name": "API Project",
            "summary": "Created through API",
            "project_lead": str(member_user.id),
        },
        format="json",
    )
    assert created.status_code == 201
    data = created.json()
    project_id = data["id"]
    assert data["project_lead_email"] == member_user.email
    assert data["members"][0]["user"] == str(member_user.id)
    assert data["milestones"] == []

    api_client.force_authenticate(user=member_user)
    patched = api_client.patch(
        f"/api/v1/projects/{project_id}/",
        {"summary": "Updated by lead via API"},
        format="json",
    )
    assert patched.status_code == 200
    assert patched.json()["summary"] == "Updated by lead via API"

    bad_transition = api_client.post(
        f"/api/v1/projects/{project_id}/status/",
        {"status": "completed"},
        format="json",
    )
    assert bad_transition.status_code == 403

    api_client.force_authenticate(user=admin_user)
    planned = api_client.post(
        f"/api/v1/projects/{project_id}/status/",
        {"status": "planning"},
        format="json",
    )
    assert planned.status_code == 200
    assert planned.json()["status"] == "planning"

    activity = api_client.get(f"/api/v1/projects/{project_id}/activity/")
    assert activity.status_code == 200
    actions = [row["action"] for row in activity.json()["results"]]
    assert "project.created" in actions
    assert "project.status_changed" in actions


def test_project_archive_restore_endpoints(api_client, admin_user, member_user, project):
    api_client.force_authenticate(user=member_user)
    assert api_client.post(f"/api/v1/projects/{project.id}/archive/").status_code == 403

    api_client.force_authenticate(user=admin_user)
    archived = api_client.post(f"/api/v1/projects/{project.id}/archive/")
    assert archived.status_code == 200
    assert archived.json()["status"] == Project.Status.ARCHIVED
    restored = api_client.post(f"/api/v1/projects/{project.id}/restore/")
    assert restored.status_code == 200
    assert restored.json()["status"] == Project.Status.DRAFT


def test_project_member_and_milestone_endpoints(api_client, admin_user, member_user, project):
    api_client.force_authenticate(user=admin_user)
    added = api_client.post(
        f"/api/v1/projects/{project.id}/members/",
        {"user": str(member_user.id), "project_role": "developer"},
        format="json",
    )
    assert added.status_code == 201
    assert added.json()["project_role"] == "developer"

    milestone = api_client.post(
        f"/api/v1/projects/{project.id}/milestones/",
        {"title": "Kickoff", "position": 1},
        format="json",
    )
    assert milestone.status_code == 201
    milestone_id = milestone.json()["id"]
    missing_title = api_client.post(
        f"/api/v1/projects/{project.id}/milestones/",
        {"description": "No title"},
        format="json",
    )
    assert missing_title.status_code == 400

    api_client.force_authenticate(user=member_user)
    assert api_client.get(f"/api/v1/projects/{project.id}/members/").status_code == 200
    assert api_client.get(f"/api/v1/projects/{project.id}/milestones/").status_code == 200
    assert (
        api_client.post(
            f"/api/v1/projects/{project.id}/milestones/",
            {"title": "Not allowed"},
            format="json",
        ).status_code
        == 403
    )
    assert (
        api_client.patch(
            f"/api/v1/projects/{project.id}/milestones/{milestone_id}/",
            {"status": "completed"},
            format="json",
        ).status_code
        == 403
    )
