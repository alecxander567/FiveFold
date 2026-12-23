"""Client activity timeline and audit recording."""

from typing import Any

from django.http import HttpRequest

from apps.audit.services import record_audit_event
from apps.clients.models import Client, ClientActivity


def record_client_activity(
    *,
    client: Client,
    actor,
    action: str,
    summary: str = "",
    metadata: dict[str, Any] | None = None,
    request: HttpRequest | None = None,
) -> ClientActivity:
    """Record a readable client timeline event and mirror it to the audit log.

    ``metadata`` must contain only safe, non-secret values (ids, field names,
    counters). Never pass tokens, passwords, or full note bodies.
    """
    safe_metadata = metadata or {}
    activity = ClientActivity.objects.create(
        client=client,
        actor=actor,
        action=action,
        summary=summary,
        metadata=safe_metadata,
    )
    record_audit_event(
        action=action,
        target_type="client",
        target_id=client.id,
        actor=actor,
        after={"summary": summary, **safe_metadata} or None,
        request=request,
    )
    return activity
