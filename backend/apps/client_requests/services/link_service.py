"""Secure public form link services.

Tokens are generated with a cryptographically secure random source, shown once
at creation, and stored only as a SHA-256 hash.
"""

import hashlib
import secrets
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.services import record_audit_event
from apps.client_requests.models import FormLink, RequestTemplate, TemplateVersion
from apps.client_requests.selectors.form_selectors import (
    get_default_template_version,
    get_latest_version,
)
from common.exceptions import (
    DomainError,
    LinkUnavailableError,
    NotFoundError,
    PermissionDeniedError,
)

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)
DEFAULT_EXPIRY_DAYS = 14
DEFAULT_MAX_SUBMISSIONS = 1
MAX_TOKEN_LENGTH = 256


def _assert_team_admin(actor: User) -> None:
    if actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(
            "Only an Administrator or Co-Administrator can manage request links."
        )


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def build_form_url(raw_token: str) -> str:
    base = settings.FRONTEND_FORM_BASE_URL.rstrip("/")
    return f"{base}/request/{raw_token}"


def _resolve_template_version(
    *,
    template: RequestTemplate | None,
    template_version: TemplateVersion | None,
) -> TemplateVersion:
    if template_version is not None:
        version = template_version
    elif template is not None:
        if not template.is_active:
            raise DomainError("This request template is not active.")
        version = get_latest_version(template.id)
        if version is None:
            raise DomainError("This request template has no questions yet.")
    else:
        version = get_default_template_version()
        if version is None:
            raise DomainError("No active default request template is configured.")
    if not version.template.is_active:
        raise DomainError("This request template is not active.")
    if not version.questions.exists():
        raise DomainError("This template version has no questions.")
    return version


def create_form_link(
    *,
    actor: User,
    client=None,
    template: RequestTemplate | None = None,
    template_version: TemplateVersion | None = None,
    expires_at=None,
    max_submissions: int | None = DEFAULT_MAX_SUBMISSIONS,
    request: HttpRequest | None = None,
) -> tuple[FormLink, str]:
    """Create a link and return ``(link, raw_token)``.

    The raw token is not stored and is returned only from this call.
    """
    _assert_team_admin(actor)
    version = _resolve_template_version(template=template, template_version=template_version)
    now = timezone.now()
    if expires_at is None:
        expires_at = now + timedelta(days=DEFAULT_EXPIRY_DAYS)
    if expires_at <= now:
        raise DomainError("Link expiry must be in the future.")
    if max_submissions is not None:
        if not isinstance(max_submissions, int) or max_submissions < 1:
            raise DomainError("The submission limit must be at least 1.")

    raw_token = generate_token()
    token_hash = hash_token(raw_token)

    with transaction.atomic():
        link = FormLink.objects.create(
            client=client,
            template_version=version,
            token_hash=token_hash,
            created_by=actor,
            expires_at=expires_at,
            max_submissions=max_submissions,
            status=FormLink.Status.ACTIVE,
            submission_count=0,
        )
        record_audit_event(
            action="client_request.link_created",
            target_type="form_link",
            target_id=link.id,
            actor=actor,
            after={
                "client_id": str(client.id) if client is not None else None,
                "template_id": str(version.template_id),
                "version_number": version.version_number,
                "expires_at": expires_at.isoformat(),
                "max_submissions": max_submissions,
            },
            request=request,
        )
    return link, raw_token


def revoke_form_link(
    *,
    actor: User,
    link_id: object,
    request: HttpRequest | None = None,
) -> FormLink:
    _assert_team_admin(actor)
    link = FormLink.objects.filter(pk=link_id).first()
    if link is None:
        raise NotFoundError("Form link not found.")
    if link.revoked_at is not None or link.status == FormLink.Status.REVOKED:
        return link
    with transaction.atomic():
        previous_status = link.status
        link.status = FormLink.Status.REVOKED
        link.revoked_at = timezone.now()
        link.save(update_fields=["status", "revoked_at", "updated_at"])
        record_audit_event(
            action="client_request.link_revoked",
            target_type="form_link",
            target_id=link.id,
            actor=actor,
            before={"status": previous_status},
            after={"status": link.status},
            request=request,
        )
    return link


def get_link_by_token(raw_token: str, *, for_update: bool = False) -> FormLink:
    if not raw_token or len(raw_token) > MAX_TOKEN_LENGTH:
        raise NotFoundError("Form link not found.")
    queryset = FormLink.objects.select_related(
        "template_version__template",
        "client",
    )
    if for_update:
        queryset = queryset.select_for_update(of=("self",))
    link = queryset.filter(token_hash=hash_token(raw_token)).first()
    if link is None:
        raise NotFoundError("Form link not found.")
    return link


def assert_link_usable(link: FormLink) -> None:
    now = timezone.now()
    if link.revoked_at is not None or link.status == FormLink.Status.REVOKED:
        raise LinkUnavailableError("This form link is no longer available.")
    if link.expires_at <= now:
        if link.status != FormLink.Status.EXPIRED:
            FormLink.objects.filter(pk=link.pk).update(
                status=FormLink.Status.EXPIRED,
                updated_at=now,
            )
            link.status = FormLink.Status.EXPIRED
        raise LinkUnavailableError("This form link has expired.")
    if link.max_submissions is not None and link.submission_count >= link.max_submissions:
        if link.status != FormLink.Status.EXHAUSTED:
            FormLink.objects.filter(pk=link.pk).update(
                status=FormLink.Status.EXHAUSTED,
                updated_at=now,
            )
            link.status = FormLink.Status.EXHAUSTED
        raise LinkUnavailableError("This form link has reached its submission limit.")
    if link.status != FormLink.Status.ACTIVE:
        raise LinkUnavailableError("This form link is no longer available.")


def resolve_usable_link(raw_token: str) -> FormLink:
    """Public lookup: invalid token -> 404, unusable link -> 410."""
    link = get_link_by_token(raw_token)
    assert_link_usable(link)
    return link


def consume_link_submission(link: FormLink) -> FormLink:
    """Count one submission on a locked link. Call inside a transaction."""
    assert_link_usable(link)
    link.submission_count += 1
    fields = ["submission_count", "updated_at"]
    if link.max_submissions is not None and link.submission_count >= link.max_submissions:
        link.status = FormLink.Status.EXHAUSTED
        fields.append("status")
    link.save(update_fields=fields)
    return link


def link_meaningful_data(link: FormLink) -> dict[str, Any]:
    """Safe summary for responses (never includes token or hash)."""
    return {
        "id": str(link.id),
        "status": link.status,
        "client_id": str(link.client_id) if link.client_id else None,
        "template_version_id": str(link.template_version_id),
        "expires_at": link.expires_at,
        "max_submissions": link.max_submissions,
        "submission_count": link.submission_count,
    }
