"""Client contact services.

A client has at most one primary contact. The rule is enforced in a
transaction here because MySQL does not support partial unique constraints.
"""

from typing import Any

from django.db import transaction
from django.http import HttpRequest

from apps.accounts.models import User
from apps.clients.models import Client, ClientContact
from apps.clients.services.activity_service import record_client_activity
from apps.clients.services.client_service import get_client
from common.exceptions import DomainError, NotFoundError, PermissionDeniedError

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)
WRITABLE_FIELDS = {"name", "role", "email", "phone", "is_primary"}


def _assert_team_admin(actor: User) -> None:
    if actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(
            "Only an Administrator or Co-Administrator can manage client contacts."
        )


def _clean_data(data: dict[str, Any]) -> dict[str, Any]:
    cleaned = {key: value for key, value in data.items() if key in WRITABLE_FIELDS}
    if "email" in cleaned:
        cleaned["email"] = (cleaned["email"] or "").strip().lower()
    if "phone" in cleaned:
        cleaned["phone"] = (cleaned["phone"] or "").strip()
    if "name" in cleaned:
        cleaned["name"] = cleaned["name"].strip()
    return cleaned


def get_contact(*, client_id: object, contact_id: object) -> ClientContact:
    contact = ClientContact.objects.filter(pk=contact_id, client_id=client_id).first()
    if contact is None:
        raise NotFoundError("Client contact not found.")
    return contact


def _clear_other_primary_contacts(*, client: Client, keep_id: object | None = None) -> None:
    queryset = ClientContact.objects.filter(client=client, is_primary=True)
    if keep_id is not None:
        queryset = queryset.exclude(pk=keep_id)
    queryset.update(is_primary=False)


def create_contact(
    *,
    actor: User,
    client_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> ClientContact:
    _assert_team_admin(actor)
    client = get_client(client_id)
    cleaned = _clean_data(data)
    if not cleaned.get("name"):
        raise DomainError("Contact name is required.")

    with transaction.atomic():
        if cleaned.get("is_primary"):
            _clear_other_primary_contacts(client=client)
        contact = ClientContact.objects.create(client=client, **cleaned)
        record_client_activity(
            client=client,
            actor=actor,
            action="client.contact_added",
            summary=f"Contact {contact.name} added.",
            metadata={"contact_id": str(contact.id), "is_primary": contact.is_primary},
            request=request,
        )
    return contact


def update_contact(
    *,
    actor: User,
    client_id: object,
    contact_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> ClientContact:
    _assert_team_admin(actor)
    client = get_client(client_id)
    contact = get_contact(client_id=client.id, contact_id=contact_id)
    cleaned = _clean_data(data)

    changed = {field: value for field, value in cleaned.items() if getattr(contact, field) != value}
    if not changed:
        return contact

    with transaction.atomic():
        if changed.get("is_primary"):
            _clear_other_primary_contacts(client=client, keep_id=contact.id)
        for field, value in changed.items():
            setattr(contact, field, value)
        contact.save(update_fields=[*changed.keys(), "updated_at"])
        record_client_activity(
            client=client,
            actor=actor,
            action="client.contact_updated",
            summary=f"Contact {contact.name} updated.",
            metadata={
                "contact_id": str(contact.id),
                "changed_fields": sorted(changed.keys()),
            },
            request=request,
        )
    return contact


def delete_contact(
    *,
    actor: User,
    client_id: object,
    contact_id: object,
    request: HttpRequest | None = None,
) -> None:
    _assert_team_admin(actor)
    client = get_client(client_id)
    contact = get_contact(client_id=client.id, contact_id=contact_id)
    contact_name = contact.name
    contact_pk = contact.id
    with transaction.atomic():
        contact.delete()
        record_client_activity(
            client=client,
            actor=actor,
            action="client.contact_removed",
            summary=f"Contact {contact_name} removed.",
            metadata={"contact_id": str(contact_pk)},
            request=request,
        )
