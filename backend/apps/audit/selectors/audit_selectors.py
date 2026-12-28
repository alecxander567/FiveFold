"""Audit event query composition."""

import uuid

from django.db.models import Q, QuerySet

from apps.audit.models import AuditEvent

AUDIT_ORDERING_FIELDS = {
    "created_at",
    "-created_at",
    "action",
    "-action",
    "target_type",
    "-target_type",
}


def _valid_uuid(value: object) -> bool:
    try:
        uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return False
    return True


def get_audit_events_queryset(
    *,
    actor_id: object | None = None,
    action: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    request_id: str | None = None,
    search: str | None = None,
    ordering: str | None = None,
) -> QuerySet[AuditEvent]:
    queryset = AuditEvent.objects.select_related("actor")
    if actor_id:
        if not _valid_uuid(actor_id):
            return queryset.none()
        queryset = queryset.filter(actor_id=actor_id)
    if action:
        queryset = queryset.filter(action=action)
    if target_type:
        queryset = queryset.filter(target_type=target_type)
    if target_id:
        queryset = queryset.filter(target_id=target_id)
    if request_id:
        queryset = queryset.filter(request_id=request_id)
    if search:
        queryset = queryset.filter(
            Q(action__icontains=search)
            | Q(target_type__icontains=search)
            | Q(target_id__icontains=search)
            | Q(actor__email__icontains=search)
        )
    if ordering and ordering in AUDIT_ORDERING_FIELDS:
        return queryset.order_by(ordering, "-created_at")
    return queryset.order_by("-created_at")
