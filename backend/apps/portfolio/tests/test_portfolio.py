import pytest

from apps.audit.models import AuditEvent
from apps.portfolio.models import MemberShowcase, ProjectShowcase, ShowcaseStatus
from apps.portfolio.selectors.portfolio_selectors import (
    get_member_showcases_queryset,
    get_project_showcases_queryset,
    get_published_member_showcases_queryset,
    get_published_project_showcases_queryset,
)
from apps.portfolio.services.member_showcase_service import (
    approve_member_showcase,
    create_member_showcase,
    publish_member_showcase,
    reject_member_showcase,
    submit_member_showcase,
    unpublish_member_showcase,
    update_member_showcase,
)
from apps.portfolio.services.project_showcase_service import (
    approve_project_showcase,
    create_project_showcase,
    publish_project_showcase,
    record_client_consent,
    reject_project_showcase,
    submit_project_showcase,
    unpublish_project_showcase,
    update_project_showcase,
)
from apps.projects.services.project_service import update_project
from common.exceptions import ConflictError, DomainError, PermissionDeniedError

pytestmark = pytest.mark.django_db


# --- Project showcase services -----------------------------------------------------


def test_create_project_showcase_defaults_normalizes_tags_and_audits(admin_user, completed_project):
    showcase = create_project_showcase(
        actor=admin_user,
        data={
            "project": completed_project,
            "technology_tags": ["Django", " React ", "django", "Vue"],
        },
    )
    assert showcase.status == ShowcaseStatus.DRAFT
    assert showcase.public_title == "Acme Portal"
    assert showcase.public_summary == "Client portal build"
    assert showcase.technology_tags == ["Django", "React", "Vue"]
    assert AuditEvent.objects.filter(
        action="portfolio.project_showcase_created",
        target_type="portfolio_project_showcase",
        target_id=str(showcase.id),
    ).exists()


def test_project_showcase_requires_completed_project_and_is_unique(
    admin_user, project, completed_project
):
    with pytest.raises(DomainError):
        create_project_showcase(actor=admin_user, data={"project": project})
    create_project_showcase(actor=admin_user, data={"project": completed_project})
    with pytest.raises(ConflictError):
        create_project_showcase(actor=admin_user, data={"project": completed_project})


def test_project_lead_can_manage_and_other_member_cannot(
    admin_user, completed_project, member_user, other_member_user
):
    update_project(
        actor=admin_user,
        project_id=completed_project.id,
        data={"project_lead": member_user},
    )
    completed_project.refresh_from_db()
    with pytest.raises(PermissionDeniedError):
        create_project_showcase(actor=other_member_user, data={"project": completed_project})

    showcase = create_project_showcase(
        actor=member_user,
        data={
            "project": completed_project,
            "public_title": "Acme Portal",
            "public_summary": "A secure client portal.",
            "challenge": "Manual workflows.",
            "solution": "Automated portal.",
        },
    )
    updated = update_project_showcase(
        actor=member_user,
        showcase_id=showcase.id,
        data={"technology_tags": ["Django", "PostgreSQL"]},
    )
    assert updated.technology_tags == ["Django", "PostgreSQL"]

    with pytest.raises(PermissionDeniedError):
        update_project_showcase(
            actor=other_member_user,
            showcase_id=showcase.id,
            data={"public_title": "Hijacked"},
        )
    submitted = submit_project_showcase(actor=member_user, showcase_id=showcase.id)
    assert submitted.status == ShowcaseStatus.PENDING_REVIEW
    with pytest.raises(DomainError):
        update_project_showcase(
            actor=member_user,
            showcase_id=showcase.id,
            data={"public_title": "Edit while pending"},
        )
    with pytest.raises(PermissionDeniedError):
        approve_project_showcase(actor=member_user, showcase_id=showcase.id)


def test_project_showcase_reject_edit_resubmit_and_approve(
    admin_user, co_admin_user, completed_project
):
    showcase = create_project_showcase(
        actor=admin_user,
        data={
            "project": completed_project,
            "public_title": "Acme Portal",
            "public_summary": "Portal summary",
        },
    )
    submit_project_showcase(actor=admin_user, showcase_id=showcase.id)
    with pytest.raises(DomainError):
        reject_project_showcase(actor=admin_user, showcase_id=showcase.id, review_notes="  ")
    rejected = reject_project_showcase(
        actor=admin_user,
        showcase_id=showcase.id,
        review_notes="Remove the internal client name.",
    )
    assert rejected.status == ShowcaseStatus.REJECTED
    assert rejected.review_notes == "Remove the internal client name."
    assert rejected.reviewed_by_id == admin_user.id

    updated = update_project_showcase(
        actor=admin_user,
        showcase_id=showcase.id,
        data={"public_summary": "Public-safe portal summary."},
    )
    assert updated.status == ShowcaseStatus.REJECTED
    resubmitted = submit_project_showcase(actor=admin_user, showcase_id=showcase.id)
    assert resubmitted.status == ShowcaseStatus.PENDING_REVIEW
    assert resubmitted.review_notes == ""
    approved = approve_project_showcase(actor=co_admin_user, showcase_id=showcase.id)
    assert approved.status == ShowcaseStatus.APPROVED
    assert approved.reviewed_by_id == co_admin_user.id
    with pytest.raises(DomainError):
        approve_project_showcase(actor=admin_user, showcase_id=showcase.id)
    actions = set(
        AuditEvent.objects.filter(target_type="portfolio_project_showcase").values_list(
            "action", flat=True
        )
    )
    assert {
        "portfolio.project_showcase_created",
        "portfolio.project_showcase_submitted",
        "portfolio.project_showcase_rejected",
        "portfolio.project_showcase_updated",
        "portfolio.project_showcase_approved",
    } <= actions


def test_project_showcase_publish_requires_approval_and_client_consent(
    admin_user, completed_project
):
    showcase = create_project_showcase(
        actor=admin_user,
        data={
            "project": completed_project,
            "public_title": "Acme Portal",
            "public_summary": "Portal summary",
        },
    )
    with pytest.raises(DomainError):
        publish_project_showcase(actor=admin_user, showcase_id=showcase.id)
    submit_project_showcase(actor=admin_user, showcase_id=showcase.id)
    approve_project_showcase(actor=admin_user, showcase_id=showcase.id)

    with pytest.raises(DomainError):
        record_client_consent(
            actor=admin_user,
            showcase_id=showcase.id,
            data={"client_identifying_content": True, "client_consent_recorded": True},
        )
    consent = record_client_consent(
        actor=admin_user,
        showcase_id=showcase.id,
        data={
            "client_identifying_content": True,
            "client_consent_recorded": True,
            "client_consent_reference": "Email approval from client on 2026-12-20",
        },
    )
    assert consent.client_identifying_content is True
    assert consent.client_consent_recorded is True
    assert consent.client_consent_recorded_by_id == admin_user.id
    assert consent.client_consent_recorded_at is not None

    published = publish_project_showcase(actor=admin_user, showcase_id=showcase.id)
    assert published.status == ShowcaseStatus.PUBLISHED
    assert published.published_at is not None
    assert get_published_project_showcases_queryset().filter(pk=showcase.id).exists()
    assert AuditEvent.objects.filter(action="portfolio.project_showcase_published").exists()

    unpublished = unpublish_project_showcase(actor=admin_user, showcase_id=showcase.id)
    assert unpublished.status == ShowcaseStatus.UNPUBLISHED
    assert unpublished.published_at is None
    assert not get_published_project_showcases_queryset().filter(pk=showcase.id).exists()
    with pytest.raises(DomainError):
        unpublish_project_showcase(actor=admin_user, showcase_id=showcase.id)


def test_project_showcase_consent_blocks_publish_of_client_identifying_content(
    admin_user, completed_project
):
    showcase = create_project_showcase(actor=admin_user, data={"project": completed_project})
    submit_project_showcase(actor=admin_user, showcase_id=showcase.id)
    approve_project_showcase(actor=admin_user, showcase_id=showcase.id)
    record_client_consent(
        actor=admin_user,
        showcase_id=showcase.id,
        data={"client_identifying_content": True, "client_consent_recorded": False},
    )
    with pytest.raises(DomainError):
        publish_project_showcase(actor=admin_user, showcase_id=showcase.id)
    assert not ProjectShowcase.objects.get(pk=showcase.id).published_at


def test_project_showcase_validation_and_tags(admin_user, completed_project):
    with pytest.raises(DomainError):
        create_project_showcase(
            actor=admin_user,
            data={"project": completed_project, "technology_tags": "Django"},
        )
    with pytest.raises(DomainError):
        create_project_showcase(
            actor=admin_user,
            data={"project": completed_project, "technology_tags": ["x" * 41]},
        )
    with pytest.raises(DomainError):
        create_project_showcase(
            actor=admin_user,
            data={"project": completed_project, "technology_tags": [f"tag{i}" for i in range(21)]},
        )
    showcase = create_project_showcase(actor=admin_user, data={"project": completed_project})
    with pytest.raises(DomainError):
        update_project_showcase(
            actor=admin_user,
            showcase_id=showcase.id,
            data={"public_title": "x" * 201},
        )


def test_project_showcase_requires_title_and_summary_to_submit(admin_user, completed_project):
    showcase = create_project_showcase(actor=admin_user, data={"project": completed_project})
    update_project_showcase(
        actor=admin_user,
        showcase_id=showcase.id,
        data={"public_title": "", "public_summary": ""},
    )
    with pytest.raises(DomainError):
        submit_project_showcase(actor=admin_user, showcase_id=showcase.id)


# --- Member showcase services ------------------------------------------------------


def test_member_creates_own_showcase_with_defaults_and_audit(member_user):
    showcase = create_member_showcase(
        actor=member_user,
        data={"skills": ["Python", "Django", "python"]},
    )
    assert showcase.status == ShowcaseStatus.DRAFT
    assert showcase.user_id == member_user.id
    assert showcase.public_name == "Member"
    assert showcase.public_title == "Backend Developer"
    assert showcase.skills == ["Python", "Django"]
    assert AuditEvent.objects.filter(
        action="portfolio.member_showcase_created",
        target_type="portfolio_member_showcase",
        target_id=str(showcase.id),
    ).exists()
    with pytest.raises(ConflictError):
        create_member_showcase(actor=member_user, data={})


def test_member_showcase_defaults_portfolio_url_from_join_request(member_user):
    from apps.accounts.models import MemberRequest

    MemberRequest.objects.create(
        user=member_user,
        portfolio_url="https://portfolio.example.com/member",
        status=MemberRequest.Status.APPROVED,
    )
    showcase = create_member_showcase(actor=member_user, data={})
    assert showcase.portfolio_url == "https://portfolio.example.com/member"
    updated = update_member_showcase(
        actor=member_user,
        showcase_id=showcase.id,
        data={"portfolio_url": "https://portfolio.example.com/updated"},
    )
    assert updated.portfolio_url == "https://portfolio.example.com/updated"


def test_member_cannot_create_showcase_for_someone_else(member_user, other_member_user):
    with pytest.raises(PermissionDeniedError):
        create_member_showcase(
            actor=member_user,
            data={"user": other_member_user},
        )


def test_member_showcase_review_and_publish_workflow(
    admin_user, co_admin_user, member_user, other_member_user
):
    showcase = create_member_showcase(
        actor=member_user,
        data={"public_name": "Member", "public_title": "Backend Developer"},
    )
    update_member_showcase(
        actor=member_user,
        showcase_id=showcase.id,
        data={"public_bio": "Builds reliable APIs.", "skills": ["Django", "REST"]},
    )
    submitted = submit_member_showcase(actor=member_user, showcase_id=showcase.id)
    assert submitted.status == ShowcaseStatus.PENDING_REVIEW
    with pytest.raises(PermissionDeniedError):
        approve_member_showcase(actor=member_user, showcase_id=showcase.id)
    with pytest.raises(PermissionDeniedError):
        approve_member_showcase(actor=other_member_user, showcase_id=showcase.id)
    with pytest.raises(DomainError):
        reject_member_showcase(actor=admin_user, showcase_id=showcase.id, review_notes="")
    rejected = reject_member_showcase(
        actor=admin_user,
        showcase_id=showcase.id,
        review_notes="Add more detail to the bio.",
    )
    assert rejected.status == ShowcaseStatus.REJECTED
    assert rejected.review_notes == "Add more detail to the bio."
    resubmitted = submit_member_showcase(actor=member_user, showcase_id=showcase.id)
    assert resubmitted.review_notes == ""
    approved = approve_member_showcase(actor=co_admin_user, showcase_id=showcase.id)
    assert approved.status == ShowcaseStatus.APPROVED
    published = publish_member_showcase(actor=admin_user, showcase_id=showcase.id)
    assert published.status == ShowcaseStatus.PUBLISHED
    assert published.published_at is not None
    assert get_published_member_showcases_queryset().filter(pk=showcase.id).exists()
    unpublished = unpublish_member_showcase(actor=admin_user, showcase_id=showcase.id)
    assert unpublished.status == ShowcaseStatus.UNPUBLISHED
    assert unpublished.published_at is None
    assert AuditEvent.objects.filter(action="portfolio.member_showcase_published").exists()


def test_member_showcase_validation_and_edit_lock(member_user):
    showcase = create_member_showcase(actor=member_user, data={"public_name": "Member"})
    with pytest.raises(DomainError):
        update_member_showcase(
            actor=member_user,
            showcase_id=showcase.id,
            data={"skills": "Django"},
        )
    with pytest.raises(DomainError):
        update_member_showcase(
            actor=member_user,
            showcase_id=showcase.id,
            data={"public_name": "x" * 151},
        )
    update_member_showcase(
        actor=member_user,
        showcase_id=showcase.id,
        data={"public_name": "   "},
    )
    with pytest.raises(DomainError):
        submit_member_showcase(actor=member_user, showcase_id=showcase.id)


# --- Selectors ----------------------------------------------------------------------


def test_showcase_querysets_scope_by_role_and_publication(
    admin_user, co_admin_user, member_user, other_member_user, completed_project, project
):
    create_project_showcase(actor=admin_user, data={"project": completed_project})
    assert get_project_showcases_queryset(user=admin_user).count() == 1
    assert get_project_showcases_queryset(user=co_admin_user).count() == 1
    assert get_project_showcases_queryset(user=other_member_user).count() == 0

    update_project(
        actor=admin_user,
        project_id=completed_project.id,
        data={"project_lead": member_user},
    )
    assert get_project_showcases_queryset(user=member_user).count() == 1

    create_member_showcase(actor=member_user, data={})
    create_member_showcase(actor=other_member_user, data={})
    assert get_member_showcases_queryset(user=admin_user).count() == 2
    assert get_member_showcases_queryset(user=member_user).count() == 1
    assert get_member_showcases_queryset(user=co_admin_user).count() == 2
    assert get_member_showcases_queryset(user=member_user, search="Other").count() == 0
    assert MemberShowcase.objects.count() == 2
    assert project.status == "planning"


def test_public_showcase_querysets_only_include_published(
    admin_user, member_user, completed_project, project
):
    showcase = create_project_showcase(
        actor=admin_user,
        data={
            "project": completed_project,
            "public_title": "Acme Portal",
            "public_summary": "Portal summary",
            "technology_tags": ["Django", "React"],
        },
    )
    assert not get_published_project_showcases_queryset().filter(pk=showcase.id).exists()
    submit_project_showcase(actor=admin_user, showcase_id=showcase.id)
    approve_project_showcase(actor=admin_user, showcase_id=showcase.id)
    assert not get_published_project_showcases_queryset().filter(pk=showcase.id).exists()
    publish_project_showcase(actor=admin_user, showcase_id=showcase.id)
    assert get_published_project_showcases_queryset().filter(pk=showcase.id).exists()
    assert get_published_project_showcases_queryset(search="Portal").count() == 1
    assert get_published_project_showcases_queryset(tag="Django").count() == 1
    assert get_published_project_showcases_queryset(tag="PHP").count() == 0

    member_showcase = create_member_showcase(actor=member_user, data={"public_name": "Member"})
    assert not get_published_member_showcases_queryset().filter(pk=member_showcase.id).exists()
    submit_member_showcase(actor=member_user, showcase_id=member_showcase.id)
    approve_member_showcase(actor=admin_user, showcase_id=member_showcase.id)
    publish_member_showcase(actor=admin_user, showcase_id=member_showcase.id)
    assert get_published_member_showcases_queryset().filter(pk=member_showcase.id).exists()
    assert get_published_member_showcases_queryset(search="Member").count() == 1
