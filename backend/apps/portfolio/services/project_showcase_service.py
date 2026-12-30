"""Project showcase drafting, review, publishing, and consent services."""

from typing import Any

from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.services import record_audit_event
from apps.portfolio.models import ProjectShowcase, ShowcaseStatus
from apps.portfolio.services.portfolio_policy import (
    EDITABLE_STATUSES,
    SUBMITTABLE_STATUSES,
    TEAM_ADMIN_ROLES,
    assert_team_admin,
    clean_text,
    normalize_tags,
)
from apps.projects.models import Project
from common.exceptions import ConflictError, DomainError, NotFoundError, PermissionDeniedError

SHOWCASABLE_PROJECT_STATUSES = (Project.Status.COMPLETED, Project.Status.ARCHIVED)


def get_project_showcase(showcase_id: object) -> ProjectShowcase:
    showcase = (
        ProjectShowcase.objects.select_related(
            "project",
            "project__project_lead",
            "submitted_by",
            "reviewed_by",
            "client_consent_recorded_by",
        )
        .filter(pk=showcase_id)
        .first()
    )
    if showcase is None:
        raise NotFoundError("Project showcase not found.")
    return showcase


def can_manage_project_showcase(actor: User, showcase: ProjectShowcase) -> bool:
    if actor.role in TEAM_ADMIN_ROLES:
        return True
    return showcase.project.project_lead_id == actor.id


def assert_can_manage_project_showcase(actor: User, showcase: ProjectShowcase) -> None:
    if not can_manage_project_showcase(actor, showcase):
        raise PermissionDeniedError(
            "Only an Administrator, Co-Administrator, or the project lead can manage this showcase."
        )


def _snapshot(showcase: ProjectShowcase) -> dict[str, Any]:
    return {
        "project_id": str(showcase.project_id),
        "status": showcase.status,
        "public_title": showcase.public_title,
        "client_identifying_content": showcase.client_identifying_content,
        "client_consent_recorded": showcase.client_consent_recorded,
        "technology_tags": list(showcase.technology_tags or []),
    }


def _lock_showcase(showcase_id: object) -> ProjectShowcase:
    showcase = (
        ProjectShowcase.objects.select_for_update(of=("self",))
        .select_related("project", "project__project_lead")
        .filter(pk=showcase_id)
        .first()
    )
    if showcase is None:
        raise NotFoundError("Project showcase not found.")
    return showcase


def create_project_showcase(
    *,
    actor: User,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> ProjectShowcase:
    project = data.get("project")
    if project is None:
        raise DomainError("A project is required for a showcase.")
    project = Project.objects.select_related("project_lead").filter(pk=project.id).first()
    if project is None:
        raise NotFoundError("Project not found.")
    if actor.role not in TEAM_ADMIN_ROLES and project.project_lead_id != actor.id:
        raise PermissionDeniedError(
            "Only an Administrator, Co-Administrator, or the project lead can create "
            "a project showcase."
        )
    if project.status not in SHOWCASABLE_PROJECT_STATUSES:
        raise DomainError("Only completed or archived projects can be submitted for showcasing.")
    if ProjectShowcase.objects.filter(project=project).exists():
        raise ConflictError("This project already has a showcase.")

    public_title = clean_text(
        data.get("public_title") if data.get("public_title") is not None else project.name,
        "Public title",
        max_length=200,
    )
    public_summary = clean_text(
        data.get("public_summary") if data.get("public_summary") is not None else project.summary,
        "Public summary",
    )
    challenge = clean_text(data.get("challenge"), "Challenge")
    solution = clean_text(data.get("solution"), "Solution")
    technology_tags = normalize_tags(data.get("technology_tags"))
    cover_image_key = clean_text(data.get("cover_image_key"), "Cover image key", max_length=255)
    public_url = clean_text(data.get("public_url"), "Public URL")

    with transaction.atomic():
        showcase = ProjectShowcase.objects.create(
            project=project,
            public_title=public_title,
            public_summary=public_summary,
            challenge=challenge,
            solution=solution,
            technology_tags=technology_tags,
            cover_image_key=cover_image_key,
            public_url=public_url,
            status=ShowcaseStatus.DRAFT,
        )
        record_audit_event(
            action="portfolio.project_showcase_created",
            target_type="portfolio_project_showcase",
            target_id=showcase.id,
            actor=actor,
            after=_snapshot(showcase),
            request=request,
        )
    return get_project_showcase(showcase.id)


def update_project_showcase(
    *,
    actor: User,
    showcase_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> ProjectShowcase:
    with transaction.atomic():
        showcase = _lock_showcase(showcase_id)
        assert_can_manage_project_showcase(actor, showcase)
        if showcase.status not in EDITABLE_STATUSES:
            raise DomainError("Only draft, rejected, or unpublished showcases can be edited.")
        changed: dict[str, Any] = {}
        if "public_title" in data:
            value = clean_text(data["public_title"], "Public title", max_length=200)
            if value != showcase.public_title:
                changed["public_title"] = value
        if "public_summary" in data:
            value = clean_text(data["public_summary"], "Public summary")
            if value != showcase.public_summary:
                changed["public_summary"] = value
        if "challenge" in data:
            value = clean_text(data["challenge"], "Challenge")
            if value != showcase.challenge:
                changed["challenge"] = value
        if "solution" in data:
            value = clean_text(data["solution"], "Solution")
            if value != showcase.solution:
                changed["solution"] = value
        if "technology_tags" in data:
            value = normalize_tags(data["technology_tags"])
            if value != list(showcase.technology_tags or []):
                changed["technology_tags"] = value
        if "cover_image_key" in data:
            value = clean_text(data["cover_image_key"], "Cover image key", max_length=255)
            if value != showcase.cover_image_key:
                changed["cover_image_key"] = value
        if "public_url" in data:
            value = clean_text(data["public_url"], "Public URL")
            if value != showcase.public_url:
                changed["public_url"] = value
        if not changed:
            return get_project_showcase(showcase.id)

        before = _snapshot(showcase)
        for field, value in changed.items():
            setattr(showcase, field, value)
        showcase.save(update_fields=[*changed.keys(), "updated_at"])
        record_audit_event(
            action="portfolio.project_showcase_updated",
            target_type="portfolio_project_showcase",
            target_id=showcase.id,
            actor=actor,
            before=before,
            after={"changed_fields": sorted(changed.keys()), **_snapshot(showcase)},
            request=request,
        )
    return get_project_showcase(showcase.id)


def submit_project_showcase(
    *,
    actor: User,
    showcase_id: object,
    request: HttpRequest | None = None,
) -> ProjectShowcase:
    with transaction.atomic():
        showcase = _lock_showcase(showcase_id)
        assert_can_manage_project_showcase(actor, showcase)
        if showcase.status not in SUBMITTABLE_STATUSES:
            raise DomainError("Only draft, rejected, or unpublished showcases can be submitted.")
        if not showcase.public_title.strip() or not showcase.public_summary.strip():
            raise DomainError("Public title and public summary are required before submitting.")
        previous = showcase.status
        showcase.status = ShowcaseStatus.PENDING_REVIEW
        showcase.submitted_by = actor
        showcase.submitted_at = timezone.now()
        showcase.reviewed_by = None
        showcase.reviewed_at = None
        showcase.review_notes = ""
        showcase.save(
            update_fields=[
                "status",
                "submitted_by",
                "submitted_at",
                "reviewed_by",
                "reviewed_at",
                "review_notes",
                "updated_at",
            ]
        )
        record_audit_event(
            action="portfolio.project_showcase_submitted",
            target_type="portfolio_project_showcase",
            target_id=showcase.id,
            actor=actor,
            before={"status": previous},
            after=_snapshot(showcase),
            request=request,
        )
    return get_project_showcase(showcase.id)


def approve_project_showcase(
    *,
    actor: User,
    showcase_id: object,
    request: HttpRequest | None = None,
) -> ProjectShowcase:
    assert_team_admin(actor, "review project showcases")
    with transaction.atomic():
        showcase = _lock_showcase(showcase_id)
        if showcase.status != ShowcaseStatus.PENDING_REVIEW:
            raise DomainError("Only showcases pending review can be approved.")
        showcase.status = ShowcaseStatus.APPROVED
        showcase.reviewed_by = actor
        showcase.reviewed_at = timezone.now()
        showcase.review_notes = ""
        showcase.save(
            update_fields=["status", "reviewed_by", "reviewed_at", "review_notes", "updated_at"]
        )
        record_audit_event(
            action="portfolio.project_showcase_approved",
            target_type="portfolio_project_showcase",
            target_id=showcase.id,
            actor=actor,
            before={"status": ShowcaseStatus.PENDING_REVIEW},
            after=_snapshot(showcase),
            request=request,
        )
    return get_project_showcase(showcase.id)


def reject_project_showcase(
    *,
    actor: User,
    showcase_id: object,
    review_notes: str,
    request: HttpRequest | None = None,
) -> ProjectShowcase:
    assert_team_admin(actor, "review project showcases")
    notes = clean_text(review_notes, "Review notes", required=True)
    with transaction.atomic():
        showcase = _lock_showcase(showcase_id)
        if showcase.status != ShowcaseStatus.PENDING_REVIEW:
            raise DomainError("Only showcases pending review can be rejected.")
        showcase.status = ShowcaseStatus.REJECTED
        showcase.reviewed_by = actor
        showcase.reviewed_at = timezone.now()
        showcase.review_notes = notes
        showcase.save(
            update_fields=["status", "reviewed_by", "reviewed_at", "review_notes", "updated_at"]
        )
        record_audit_event(
            action="portfolio.project_showcase_rejected",
            target_type="portfolio_project_showcase",
            target_id=showcase.id,
            actor=actor,
            before={"status": ShowcaseStatus.PENDING_REVIEW},
            after={**_snapshot(showcase), "review_notes": notes},
            request=request,
        )
    return get_project_showcase(showcase.id)


def publish_project_showcase(
    *,
    actor: User,
    showcase_id: object,
    request: HttpRequest | None = None,
) -> ProjectShowcase:
    assert_team_admin(actor, "publish project showcases")
    with transaction.atomic():
        showcase = _lock_showcase(showcase_id)
        if showcase.status != ShowcaseStatus.APPROVED:
            raise DomainError("Only approved showcases can be published.")
        if not showcase.public_title.strip() or not showcase.public_summary.strip():
            raise DomainError("Public title and public summary are required before publishing.")
        if showcase.client_identifying_content and (
            not showcase.client_consent_recorded or not showcase.client_consent_reference.strip()
        ):
            raise DomainError("Record client consent before publishing client-identifying content.")
        showcase.status = ShowcaseStatus.PUBLISHED
        showcase.published_at = timezone.now()
        showcase.save(update_fields=["status", "published_at", "updated_at"])
        record_audit_event(
            action="portfolio.project_showcase_published",
            target_type="portfolio_project_showcase",
            target_id=showcase.id,
            actor=actor,
            before={"status": ShowcaseStatus.APPROVED},
            after=_snapshot(showcase),
            request=request,
        )
    return get_project_showcase(showcase.id)


def unpublish_project_showcase(
    *,
    actor: User,
    showcase_id: object,
    request: HttpRequest | None = None,
) -> ProjectShowcase:
    assert_team_admin(actor, "unpublish project showcases")
    with transaction.atomic():
        showcase = _lock_showcase(showcase_id)
        if showcase.status != ShowcaseStatus.PUBLISHED:
            raise DomainError("Only published showcases can be unpublished.")
        showcase.status = ShowcaseStatus.UNPUBLISHED
        showcase.published_at = None
        showcase.save(update_fields=["status", "published_at", "updated_at"])
        record_audit_event(
            action="portfolio.project_showcase_unpublished",
            target_type="portfolio_project_showcase",
            target_id=showcase.id,
            actor=actor,
            before={"status": ShowcaseStatus.PUBLISHED},
            after=_snapshot(showcase),
            request=request,
        )
    return get_project_showcase(showcase.id)


def record_client_consent(
    *,
    actor: User,
    showcase_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> ProjectShowcase:
    assert_team_admin(actor, "record client consent")
    with transaction.atomic():
        showcase = _lock_showcase(showcase_id)
        identifying = (
            bool(data["client_identifying_content"])
            if data.get("client_identifying_content") is not None
            else showcase.client_identifying_content
        )
        consent = (
            bool(data["client_consent_recorded"])
            if data.get("client_consent_recorded") is not None
            else showcase.client_consent_recorded
        )
        reference = clean_text(
            data["client_consent_reference"]
            if data.get("client_consent_reference") is not None
            else showcase.client_consent_reference,
            "Client consent reference",
        )
        if consent and not reference:
            raise DomainError("A client consent reference is required when consent is recorded.")
        before = {
            "client_identifying_content": showcase.client_identifying_content,
            "client_consent_recorded": showcase.client_consent_recorded,
            "client_consent_reference": showcase.client_consent_reference,
        }
        now = timezone.now()
        showcase.client_identifying_content = identifying
        showcase.client_consent_recorded = consent
        showcase.client_consent_reference = reference
        if consent:
            showcase.client_consent_recorded_by = actor
            showcase.client_consent_recorded_at = now
        else:
            showcase.client_consent_recorded_by = None
            showcase.client_consent_recorded_at = None
        showcase.save(
            update_fields=[
                "client_identifying_content",
                "client_consent_recorded",
                "client_consent_reference",
                "client_consent_recorded_by",
                "client_consent_recorded_at",
                "updated_at",
            ]
        )
        record_audit_event(
            action=(
                "portfolio.client_consent_recorded"
                if consent
                else "portfolio.client_consent_updated"
            ),
            target_type="portfolio_project_showcase",
            target_id=showcase.id,
            actor=actor,
            before=before,
            after={
                "client_identifying_content": identifying,
                "client_consent_recorded": consent,
                "client_consent_reference": reference,
            },
            request=request,
        )
    return get_project_showcase(showcase.id)
