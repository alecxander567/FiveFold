"""Client record services.

Duplicate policy: a new or edited client is rejected with a conflict when its
email or phone matches another client, unless the caller explicitly confirms
the duplicate (``confirm_duplicate=True``). The API exposes a read-only
duplicate check so the frontend can warn before submitting.
"""

from typing import Any

from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.http import HttpRequest

from apps.accounts.models import User
from apps.clients.models import Client
from apps.clients.services.activity_service import record_client_activity
from common.exceptions import ConflictError, NotFoundError, PermissionDeniedError

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)
WRITABLE_FIELDS = {
    "client_type",
    "name",
    "organization_name",
    "primary_email",
    "primary_phone",
    "website",
    "industry",
    "service_type",
    "status",
}


def _assert_team_admin(actor: User) -> None:
    if actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(
            "Only an Administrator or Co-Administrator can manage client records."
        )


def normalize_email(value: str | None) -> str:
    return (value or "").strip().lower()


def normalize_phone(value: str | None) -> str:
    return (value or "").strip()


def get_client(client_id: object) -> Client:
    client = Client.objects.select_related("created_by").filter(pk=client_id).first()
    if client is None:
        raise NotFoundError("Client not found.")
    return client


def find_potential_duplicates(
    *,
    email: str | None = None,
    phone: str | None = None,
    exclude_id: object | None = None,
) -> QuerySet[Client]:
    """Return clients matching the supplied email or phone."""
    email = normalize_email(email)
    phone = normalize_phone(phone)
    conditions = Q()
    if email:
        conditions |= Q(primary_email__iexact=email)
    if phone:
        conditions |= Q(primary_phone=phone)
    if not conditions:
        return Client.objects.none()

    queryset = (
        Client.objects.select_related("created_by")
        .annotate(contact_count=Count("contacts", distinct=True))
        .filter(conditions)
    )
    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)
    return queryset.distinct()


def _assert_duplicate_policy(
    *,
    data: dict[str, Any],
    exclude_id: object | None = None,
    confirm_duplicate: bool,
) -> None:
    if confirm_duplicate:
        return
    duplicates = find_potential_duplicates(
        email=data.get("primary_email"),
        phone=data.get("primary_phone"),
        exclude_id=exclude_id,
    )
    if duplicates.exists():
        raise ConflictError(
            "A client with this email or phone already exists. "
            "Review the duplicates or resubmit with confirm_duplicate=true."
        )


def _clean_data(data: dict[str, Any]) -> dict[str, Any]:
    cleaned = {key: value for key, value in data.items() if key in WRITABLE_FIELDS}
    if "primary_email" in cleaned:
        cleaned["primary_email"] = normalize_email(cleaned["primary_email"])
    if "primary_phone" in cleaned:
        cleaned["primary_phone"] = normalize_phone(cleaned["primary_phone"])
    if "name" in cleaned:
        cleaned["name"] = cleaned["name"].strip()
    return cleaned


def create_client(
    *,
    actor: User,
    data: dict[str, Any],
    confirm_duplicate: bool = False,
    request: HttpRequest | None = None,
) -> Client:
    _assert_team_admin(actor)
    cleaned = _clean_data(data)
    _assert_duplicate_policy(
        data=cleaned,
        confirm_duplicate=confirm_duplicate,
    )

    with transaction.atomic():
        client = Client.objects.create(created_by=actor, **cleaned)
        record_client_activity(
            client=client,
            actor=actor,
            action="client.created",
            summary=f"Client {client.display_name} created.",
            metadata={"status": client.status, "service_type": client.service_type},
            request=request,
        )
    return get_client(client.id)


def update_client(
    *,
    actor: User,
    client_id: object,
    data: dict[str, Any],
    confirm_duplicate: bool = False,
    request: HttpRequest | None = None,
) -> Client:
    _assert_team_admin(actor)
    client = get_client(client_id)
    cleaned = _clean_data(data)

    duplicate_fields = {"primary_email", "primary_phone"} & cleaned.keys()
    if duplicate_fields:
        duplicate_data = {
            "primary_email": client.primary_email,
            "primary_phone": client.primary_phone,
            **cleaned,
        }
        _assert_duplicate_policy(
            data=duplicate_data,
            exclude_id=client.id,
            confirm_duplicate=confirm_duplicate,
        )

    changed: dict[str, Any] = {}
    for field, value in cleaned.items():
        if getattr(client, field) != value:
            changed[field] = value

    if not changed:
        return client

    previous_status = client.status
    with transaction.atomic():
        for field, value in changed.items():
            setattr(client, field, value)
        client.save(update_fields=[*changed.keys(), "updated_at"])

        if "status" in changed and changed["status"] != previous_status:
            record_client_activity(
                client=client,
                actor=actor,
                action="client.status_changed",
                summary=f"Status changed from {previous_status} to {client.status}.",
                metadata={"before": previous_status, "after": client.status},
                request=request,
            )
        else:
            record_client_activity(
                client=client,
                actor=actor,
                action="client.updated",
                summary="Client details updated.",
                metadata={"changed_fields": sorted(changed.keys())},
                request=request,
            )
    return get_client(client.id)


def archive_client(
    *,
    actor: User,
    client_id: object,
    request: HttpRequest | None = None,
) -> Client:
    """Archive a client instead of hard-deleting it, preserving history."""
    _assert_team_admin(actor)
    client = get_client(client_id)
    if client.status == Client.Status.ARCHIVED:
        return client

    with transaction.atomic():
        previous_status = client.status
        client.status = Client.Status.ARCHIVED
        client.save(update_fields=["status", "updated_at"])
        record_client_activity(
            client=client,
            actor=actor,
            action="client.archived",
            summary=f"Client archived (was {previous_status}).",
            metadata={"before": previous_status, "after": client.status},
            request=request,
        )
    return get_client(client.id)
