import pytest

from apps.accounts.models import User
from apps.audit.models import AuditEvent
from apps.portfolio.models import MemberShowcase, ProjectShowcase
from apps.portfolio.services.member_showcase_service import (
    approve_member_showcase,
    publish_member_showcase,
    submit_member_showcase,
)
from apps.portfolio.services.project_showcase_service import (
    approve_project_showcase,
    create_project_showcase,
    publish_project_showcase,
    submit_project_showcase,
)
from apps.projects.services.project_service import update_project
from common.exceptions import DomainError, PermissionDeniedError

pytestmark = pytest.mark.django_db

PROJECT_PUBLIC_FIELDS = {
    "id",
    "public_title",
    "public_summary",
    "challenge",
    "solution",
    "technology_tags",
    "cover_image_key",
    "public_url",
    "published_at",
}
MEMBER_PUBLIC_FIELDS = {
    "id",
    "public_name",
    "public_title",
    "public_bio",
    "skills",
    "portfolio_url",
    "published_at",
}


def _published_showcases(admin_user, completed_project, member_user):
    project_showcase = create_project_showcase(
        actor=admin_user,
        data={
            "project": completed_project,
            "public_title": "Acme Portal",
            "public_summary": "A secure client portal.",
            "challenge": "Manual work.",
            "solution": "Automated portal.",
            "technology_tags": ["Django", "React"],
        },
    )
    submit_project_showcase(actor=admin_user, showcase_id=project_showcase.id)
    approve_project_showcase(actor=admin_user, showcase_id=project_showcase.id)
    publish_project_showcase(actor=admin_user, showcase_id=project_showcase.id)

    member_showcase = MemberShowcase.objects.create(
        user=member_user,
        public_name="Member",
        public_title="Backend Developer",
        public_bio="Builds APIs.",
        skills=["Django"],
    )
    submit_member_showcase(actor=member_user, showcase_id=member_showcase.id)
    approve_member_showcase(actor=admin_user, showcase_id=member_showcase.id)
    publish_member_showcase(actor=admin_user, showcase_id=member_showcase.id)
    return project_showcase, member_showcase


def test_public_portfolio_endpoints_only_return_published_allowlisted_fields(
    api_client, admin_user, completed_project, member_user, other_member_user
):
    project_showcase, member_showcase = _published_showcases(
        admin_user, completed_project, member_user
    )
    # A second project in a pre-publish status must stay hidden.
    from apps.clients.services.client_service import create_client
    from apps.projects.models import Project
    from apps.projects.services.project_service import create_project

    client = create_client(actor=admin_user, data={"name": "Hidden Co"})
    hidden_project = create_project(
        actor=admin_user,
        data={"client": client, "name": "Hidden Project", "status": "planning"},
    )
    hidden_project.status = Project.Status.COMPLETED
    hidden_project.save(update_fields=["status", "updated_at"])
    hidden_showcase = create_project_showcase(
        actor=admin_user,
        data={"project": hidden_project, "public_title": "Hidden", "public_summary": "Hidden"},
    )
    submit_project_showcase(actor=admin_user, showcase_id=hidden_showcase.id)
    approve_project_showcase(actor=admin_user, showcase_id=hidden_showcase.id)
    hidden_member = MemberShowcase.objects.create(user=other_member_user, public_name="Other")
    submit_member_showcase(actor=other_member_user, showcase_id=hidden_member.id)
    approve_member_showcase(actor=admin_user, showcase_id=hidden_member.id)

    projects_response = api_client.get("/api/v1/public/portfolio/projects/")
    assert projects_response.status_code == 200
    projects_data = projects_response.json()
    assert projects_data["count"] == 1
    assert set(projects_data["results"][0].keys()) == PROJECT_PUBLIC_FIELDS
    assert projects_data["results"][0]["public_title"] == "Acme Portal"

    project_detail = api_client.get(f"/api/v1/public/portfolio/projects/{project_showcase.id}/")
    assert project_detail.status_code == 200
    assert set(project_detail.json().keys()) == PROJECT_PUBLIC_FIELDS
    assert (
        api_client.get(f"/api/v1/public/portfolio/projects/{hidden_showcase.id}/").status_code
        == 404
    )
    assert "client" not in project_detail.json()

    members_response = api_client.get("/api/v1/public/portfolio/members/")
    assert members_response.status_code == 200
    members_data = members_response.json()
    assert members_data["count"] == 1
    assert set(members_data["results"][0].keys()) == MEMBER_PUBLIC_FIELDS

    member_detail = api_client.get(f"/api/v1/public/portfolio/members/{member_showcase.id}/")
    assert member_detail.status_code == 200
    assert set(member_detail.json().keys()) == MEMBER_PUBLIC_FIELDS
    assert "user" not in member_detail.json()
    assert "email" not in member_detail.json()
    assert (
        api_client.get(f"/api/v1/public/portfolio/members/{hidden_member.id}/").status_code == 404
    )

    assert (
        api_client.post("/api/v1/public/portfolio/projects/", {}, format="json").status_code == 405
    )
    assert (
        api_client.post("/api/v1/public/portfolio/members/", {}, format="json").status_code == 405
    )
    assert (
        api_client.get(
            "/api/v1/public/portfolio/projects/00000000-0000-0000-0000-000000000000/"
        ).status_code
        == 404
    )


def test_project_lead_can_create_and_submit_showcase_via_api(
    api_client, admin_user, completed_project, member_user, other_member_user
):
    update_project(
        actor=admin_user,
        project_id=completed_project.id,
        data={"project_lead": member_user},
    )
    api_client.force_authenticate(user=other_member_user)
    denied = api_client.post(
        "/api/v1/portfolio/project-showcases/",
        {"project": str(completed_project.id)},
        format="json",
    )
    assert denied.status_code == 403

    api_client.force_authenticate(user=member_user)
    created = api_client.post(
        "/api/v1/portfolio/project-showcases/",
        {
            "project": str(completed_project.id),
            "public_title": "Acme Portal",
            "public_summary": "A public-safe portal summary.",
            "technology_tags": ["Django", "React"],
        },
        format="json",
    )
    assert created.status_code == 201, created.content
    showcase_id = created.json()["id"]
    assert created.json()["status"] == "draft"
    assert created.json()["technology_tags"] == ["Django", "React"]

    patched = api_client.patch(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/",
        {"challenge": "Manual process.", "solution": "Automated workflow."},
        format="json",
    )
    assert patched.status_code == 200
    assert patched.json()["solution"] == "Automated workflow."

    listing = api_client.get("/api/v1/portfolio/project-showcases/")
    assert listing.status_code == 200
    assert listing.json()["count"] == 1

    submitted = api_client.post(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/submit/",
        {},
        format="json",
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "pending_review"

    approve_denied = api_client.post(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/approve/",
        {},
        format="json",
    )
    assert approve_denied.status_code == 403
    publish_denied = api_client.post(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/publish/",
        {},
        format="json",
    )
    assert publish_denied.status_code == 403
    consent_denied = api_client.post(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/client-consent/",
        {"client_identifying_content": True},
        format="json",
    )
    assert consent_denied.status_code == 403


def test_admin_project_showcase_api_review_consent_publish_and_audit(
    api_client, admin_user, completed_project
):
    api_client.force_authenticate(user=admin_user)
    created = api_client.post(
        "/api/v1/portfolio/project-showcases/",
        {
            "project": str(completed_project.id),
            "public_title": "Acme Portal",
            "public_summary": "Portal summary.",
        },
        format="json",
    )
    assert created.status_code == 201
    showcase_id = created.json()["id"]

    submitted = api_client.post(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/submit/",
        {},
        format="json",
    )
    assert submitted.status_code == 200
    approve = api_client.post(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/approve/",
        {},
        format="json",
    )
    assert approve.status_code == 200
    consent = api_client.post(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/client-consent/",
        {
            "client_identifying_content": True,
            "client_consent_recorded": True,
            "client_consent_reference": "Signed consent form",
        },
        format="json",
    )
    assert consent.status_code == 200
    assert consent.json()["client_consent_recorded"] is True
    published = api_client.post(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/publish/",
        {},
        format="json",
    )
    assert published.status_code == 200
    assert published.json()["status"] == "published"
    assert api_client.get("/api/v1/public/portfolio/projects/").json()["count"] == 1

    unpublish = api_client.post(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/unpublish/",
        {},
        format="json",
    )
    assert unpublish.status_code == 200
    assert api_client.get("/api/v1/public/portfolio/projects/").json()["count"] == 0

    actions = set(
        AuditEvent.objects.filter(target_type="portfolio_project_showcase").values_list(
            "action", flat=True
        )
    )
    assert "portfolio.project_showcase_published" in actions
    assert "portfolio.client_consent_recorded" in actions


def test_project_showcase_api_reject_and_validation_errors(
    api_client, admin_user, completed_project
):
    api_client.force_authenticate(user=admin_user)
    created = api_client.post(
        "/api/v1/portfolio/project-showcases/",
        {"project": str(completed_project.id)},
        format="json",
    )
    assert created.status_code == 201
    showcase_id = created.json()["id"]
    duplicate = api_client.post(
        "/api/v1/portfolio/project-showcases/",
        {"project": str(completed_project.id)},
        format="json",
    )
    assert duplicate.status_code == 409
    api_client.post(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/submit/",
        {},
        format="json",
    )
    missing_notes = api_client.post(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/reject/",
        {"review_notes": " "},
        format="json",
    )
    assert missing_notes.status_code == 400
    rejected = api_client.post(
        f"/api/v1/portfolio/project-showcases/{showcase_id}/reject/",
        {"review_notes": "Needs a clearer summary."},
        format="json",
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["review_notes"] == "Needs a clearer summary."


def test_member_showcase_api_flow_and_scope(api_client, admin_user, member_user, other_member_user):
    api_client.force_authenticate(user=member_user)
    created = api_client.post(
        "/api/v1/portfolio/member-showcases/",
        {
            "public_name": "Member",
            "public_title": "Backend Developer",
            "public_bio": "Builds APIs.",
            "skills": ["Django", "REST"],
        },
        format="json",
    )
    assert created.status_code == 201, created.content
    showcase_id = created.json()["id"]
    assert created.json()["status"] == "draft"
    assert created.json()["public_name"] == "Member"

    duplicate = api_client.post(
        "/api/v1/portfolio/member-showcases/",
        {"public_name": "Duplicate"},
        format="json",
    )
    assert duplicate.status_code == 409

    forbidden_target = api_client.post(
        "/api/v1/portfolio/member-showcases/",
        {"user": str(other_member_user.id), "public_name": "Other"},
        format="json",
    )
    assert forbidden_target.status_code == 403

    patched = api_client.patch(
        f"/api/v1/portfolio/member-showcases/{showcase_id}/",
        {"public_bio": "Updated bio."},
        format="json",
    )
    assert patched.status_code == 200
    submitted = api_client.post(
        f"/api/v1/portfolio/member-showcases/{showcase_id}/submit/",
        {},
        format="json",
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "pending_review"
    approve_denied = api_client.post(
        f"/api/v1/portfolio/member-showcases/{showcase_id}/approve/",
        {},
        format="json",
    )
    assert approve_denied.status_code == 403

    api_client.force_authenticate(user=other_member_user)
    assert api_client.get(f"/api/v1/portfolio/member-showcases/{showcase_id}/").status_code == 403
    assert api_client.get("/api/v1/portfolio/member-showcases/").json()["count"] == 0

    api_client.force_authenticate(user=admin_user)
    listing = api_client.get("/api/v1/portfolio/member-showcases/")
    assert listing.status_code == 200
    assert listing.json()["count"] == 1
    approved = api_client.post(
        f"/api/v1/portfolio/member-showcases/{showcase_id}/approve/",
        {},
        format="json",
    )
    assert approved.status_code == 200
    published = api_client.post(
        f"/api/v1/portfolio/member-showcases/{showcase_id}/publish/",
        {},
        format="json",
    )
    assert published.status_code == 200
    assert published.json()["status"] == "published"
    assert api_client.get("/api/v1/public/portfolio/members/").json()["count"] == 1

    admin_created_for_other = api_client.post(
        "/api/v1/portfolio/member-showcases/",
        {"user": str(other_member_user.id), "public_name": "Other Member"},
        format="json",
    )
    assert admin_created_for_other.status_code == 201


def test_showcase_actions_enforce_auth_and_roles(api_client, member_user, completed_project):
    assert api_client.get("/api/v1/portfolio/project-showcases/").status_code in (401, 403)
    assert api_client.get("/api/v1/portfolio/member-showcases/").status_code in (401, 403)
    api_client.force_authenticate(user=member_user)
    assert api_client.get("/api/v1/portfolio/project-showcases/").status_code == 200
    assert api_client.get("/api/v1/portfolio/member-showcases/").status_code == 200
    denied = api_client.post(
        "/api/v1/portfolio/project-showcases/",
        {"project": str(completed_project.id)},
        format="json",
    )
    assert denied.status_code == 403
    assert ProjectShowcase.objects.count() == 0
    with pytest.raises((DomainError, PermissionDeniedError)):
        create_project_showcase(
            actor=User.objects.get(email=member_user.email),
            data={"project": completed_project},
        )
