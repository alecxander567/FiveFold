"""Member showcase drafting, review, and publishing services."""

from typing import Any

from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import MemberRequest, User
from apps.audit.services import record_audit_event
from apps.portfolio.models import MemberShowcase, ShowcaseStatus
from apps.portfolio.services.portfolio_policy import (
    EDITABLE_STATUSES,
    SUBMITTABLE_STATUSES,
    TEAM_ADMIN_ROLES,
    assert_team_admin,
    clean_text,
    normalize_tags,
)
from apps.projects.services.project_service import user_is_approved_member
from common.exceptions import ConflictError, DomainError, NotFoundError, PermissionDeniedError


def get_member_showcase(showcase_id: object) -> MemberShowcase:
    showcase = (
        MemberShowcase.objects.select_related("user", "submitted_by", "reviewed_by")
        .filter(pk=showcase_id)
        .first()
    )
    if showcase is None:
        raise NotFoundError("Member showcase not found.")
    return showcase


def can_manage_member_showcase(actor: User, showcase: MemberShowcase) -> bool:
    if actor.role in TEAM_ADMIN_ROLES:
        return True
    return showcase.user_id == actor.id


def assert_can_manage_member_showcase(actor: User, showcase: MemberShowcase) -> None:
    if not can_manage_member_showcase(actor, showcase):
        raise PermissionDeniedError(
            "Only the member or an Administrator or Co-Administrator can manage this showcase."
        )


def _snapshot(showcase: MemberShowcase) -> dict[str, Any]:
    return {
        "user_id": str(showcase.user_id),
        "status": showcase.status,
        "public_name": showcase.public_name,
        "public_title": showcase.public_title,
        "skills": list(showcase.skills or []),
    }


def _lock_showcase(showcase_id: object) -> MemberShowcase:
    showcase = (
        MemberShowcase.objects.select_for_update(of=("self",))
        .select_related("user")
        .filter(pk=showcase_id)
        .first()
    )
    if showcase is None:
        raise NotFoundError("Member showcase not found.")
    return showcase


def _default_public_name(user: User) -> str:
    profile = getattr(user, "profile", None)
    display_name = (getattr(profile, "display_name", "") or "").strip()
    if display_name:
        return display_name
    full_name = user.get_full_name().strip()
    if full_name and full_name != user.email:
        return full_name
    return ""


def _default_public_title(user: User) -> str:
    profile = getattr(user, "profile", None)
    return (getattr(profile, "job_title", "") or "").strip()


def _default_portfolio_url(user: User) -> str:
    join_request = (
        MemberRequest.objects.filter(user=user)
        .exclude(portfolio_url="")
        .order_by("-created_at")
        .first()
    )
    return join_request.portfolio_url if join_request else ""


def create_member_showcase(
    *,
    actor: User,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> MemberShowcase:
    if not user_is_approved_member(actor):
        raise PermissionDeniedError("Only approved team members can manage a member showcase.")
    target_user = data.get("user") or actor
    if target_user.id != actor.id and actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(
            "Only an Administrator or Co-Administrator can create another member's showcase."
        )
    if not user_is_approved_member(target_user):
        raise DomainError("Showcases can only be created for an active approved team member.")
    if MemberShowcase.objects.filter(user=target_user).exists():
        raise ConflictError("This member already has a showcase.")

    public_name = clean_text(
        data.get("public_name")
        if data.get("public_name") is not None
        else _default_public_name(target_user),
        "Public name",
        max_length=150,
    )
    public_title = clean_text(
        data.get("public_title")
        if data.get("public_title") is not None
        else _default_public_title(target_user),
        "Public title",
        max_length=150,
    )
    public_bio = clean_text(data.get("public_bio"), "Public bio")
    skills = normalize_tags(data.get("skills"), "Skills")
    portfolio_url = clean_text(
        data.get("portfolio_url")
        if data.get("portfolio_url") is not None
        else _default_portfolio_url(target_user),
        "Portfolio URL",
        max_length=200,
    )

    with transaction.atomic():
        showcase = MemberShowcase.objects.create(
            user=target_user,
            public_name=public_name,
            public_title=public_title,
            public_bio=public_bio,
            skills=skills,
            portfolio_url=portfolio_url,
            status=ShowcaseStatus.DRAFT,
        )
        record_audit_event(
            action="portfolio.member_showcase_created",
            target_type="portfolio_member_showcase",
            target_id=showcase.id,
            actor=actor,
            after=_snapshot(showcase),
            request=request,
        )
    return get_member_showcase(showcase.id)


def update_member_showcase(
    *,
    actor: User,
    showcase_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> MemberShowcase:
    with transaction.atomic():
        showcase = _lock_showcase(showcase_id)
        assert_can_manage_member_showcase(actor, showcase)
        if showcase.status not in EDITABLE_STATUSES:
            raise DomainError("Only draft, rejected, or unpublished showcases can be edited.")
        changed: dict[str, Any] = {}
        if "public_name" in data:
            value = clean_text(data["public_name"], "Public name", max_length=150)
            if value != showcase.public_name:
                changed["public_name"] = value
        if "public_title" in data:
            value = clean_text(data["public_title"], "Public title", max_length=150)
            if value != showcase.public_title:
                changed["public_title"] = value
        if "public_bio" in data:
            value = clean_text(data["public_bio"], "Public bio")
            if value != showcase.public_bio:
                changed["public_bio"] = value
        if "skills" in data:
            value = normalize_tags(data["skills"], "Skills")
            if value != list(showcase.skills or []):
                changed["skills"] = value
        if "portfolio_url" in data:
            value = clean_text(data["portfolio_url"], "Portfolio URL", max_length=200)
            if value != showcase.portfolio_url:
                changed["portfolio_url"] = value
        if not changed:
            return get_member_showcase(showcase.id)

        before = _snapshot(showcase)
        for field, value in changed.items():
            setattr(showcase, field, value)
        showcase.save(update_fields=[*changed.keys(), "updated_at"])
        record_audit_event(
            action="portfolio.member_showcase_updated",
            target_type="portfolio_member_showcase",
            target_id=showcase.id,
            actor=actor,
            before=before,
            after={"changed_fields": sorted(changed.keys()), **_snapshot(showcase)},
            request=request,
        )
    return get_member_showcase(showcase.id)


def submit_member_showcase(
    *,
    actor: User,
    showcase_id: object,
    request: HttpRequest | None = None,
) -> MemberShowcase:
    with transaction.atomic():
        showcase = _lock_showcase(showcase_id)
        assert_can_manage_member_showcase(actor, showcase)
        if showcase.status not in SUBMITTABLE_STATUSES:
            raise DomainError("Only draft, rejected, or unpublished showcases can be submitted.")
        if not showcase.public_name.strip():
            raise DomainError("A public name is required before submitting.")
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
            action="portfolio.member_showcase_submitted",
            target_type="portfolio_member_showcase",
            target_id=showcase.id,
            actor=actor,
            before={"status": previous},
            after=_snapshot(showcase),
            request=request,
        )
    return get_member_showcase(showcase.id)


def approve_member_showcase(
    *,
    actor: User,
    showcase_id: object,
    request: HttpRequest | None = None,
) -> MemberShowcase:
    assert_team_admin(actor, "review member showcases")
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
            action="portfolio.member_showcase_approved",
            target_type="portfolio_member_showcase",
            target_id=showcase.id,
            actor=actor,
            before={"status": ShowcaseStatus.PENDING_REVIEW},
            after=_snapshot(showcase),
            request=request,
        )
    return get_member_showcase(showcase.id)


def reject_member_showcase(
    *,
    actor: User,
    showcase_id: object,
    review_notes: str,
    request: HttpRequest | None = None,
) -> MemberShowcase:
    assert_team_admin(actor, "review member showcases")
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
            action="portfolio.member_showcase_rejected",
            target_type="portfolio_member_showcase",
            target_id=showcase.id,
            actor=actor,
            before={"status": ShowcaseStatus.PENDING_REVIEW},
            after={**_snapshot(showcase), "review_notes": notes},
            request=request,
        )
    return get_member_showcase(showcase.id)


def publish_member_showcase(
    *,
    actor: User,
    showcase_id: object,
    request: HttpRequest | None = None,
) -> MemberShowcase:
    assert_team_admin(actor, "publish member showcases")
    with transaction.atomic():
        showcase = _lock_showcase(showcase_id)
        if showcase.status != ShowcaseStatus.APPROVED:
            raise DomainError("Only approved showcases can be published.")
        if not showcase.public_name.strip():
            raise DomainError("A public name is required before publishing.")
        showcase.status = ShowcaseStatus.PUBLISHED
        showcase.published_at = timezone.now()
        showcase.save(update_fields=["status", "published_at", "updated_at"])
        record_audit_event(
            action="portfolio.member_showcase_published",
            target_type="portfolio_member_showcase",
            target_id=showcase.id,
            actor=actor,
            before={"status": ShowcaseStatus.APPROVED},
            after=_snapshot(showcase),
            request=request,
        )
    return get_member_showcase(showcase.id)


def unpublish_member_showcase(
    *,
    actor: User,
    showcase_id: object,
    request: HttpRequest | None = None,
) -> MemberShowcase:
    assert_team_admin(actor, "unpublish member showcases")
    with transaction.atomic():
        showcase = _lock_showcase(showcase_id)
        if showcase.status != ShowcaseStatus.PUBLISHED:
            raise DomainError("Only published showcases can be unpublished.")
        showcase.status = ShowcaseStatus.UNPUBLISHED
        showcase.published_at = None
        showcase.save(update_fields=["status", "published_at", "updated_at"])
        record_audit_event(
            action="portfolio.member_showcase_unpublished",
            target_type="portfolio_member_showcase",
            target_id=showcase.id,
            actor=actor,
            before={"status": ShowcaseStatus.PUBLISHED},
            after=_snapshot(showcase),
            request=request,
        )
    return get_member_showcase(showcase.id)
