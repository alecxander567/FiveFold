"""Audit event recording service."""

from typing import Any

from django.db.models import Model
from django.http import HttpRequest

from .models import AuditEvent


def record_audit_event(
    *,
    action: str,
    target_type: str,
    target_id: object,
    actor: Model | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    request: HttpRequest | None = None,
) -> AuditEvent:
    """Create an audit event. Callers must pass only safe snapshot values."""
    request_id = ""
    ip_address = None
    if request is not None:
        request_id = (
            getattr(request, "request_id", "") or request.headers.get("X-Request-ID") or ""
        )[:64]
        ip_address = request.META.get("REMOTE_ADDR") or None

    return AuditEvent.objects.create(
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        before_json=before,
        after_json=after,
        request_id=request_id,
        ip_address=ip_address,
    )
