"""Private internal client note services.

Notes are internal-only. The API restricts them to Administrators and
Co-Administrators and never includes them in general client responses.
"""

from typing import Any

from django.db import transaction
from django.http import HttpRequest

from apps.accounts.models import User
from apps.clients.models import ClientNote
from apps.clients.services.activity_service import record_client_activity
from apps.clients.services.client_service import get_client
from common.exceptions import DomainError, NotFoundError, PermissionDeniedError

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)


def _assert_team_admin(actor: User) -> None:
    if actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(
            "Only an Administrator or Co-Administrator can manage internal client notes."
        )


def get_note(*, client_id: object, note_id: object) -> ClientNote:
    note = ClientNote.objects.filter(pk=note_id, client_id=client_id).first()
    if note is None:
        raise NotFoundError("Client note not found.")
    return note


def create_note(
    *,
    actor: User,
    client_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> ClientNote:
    _assert_team_admin(actor)
    client = get_client(client_id)
    body = (data.get("body") or "").strip()
    if not body:
        raise DomainError("Note body is required.")

    with transaction.atomic():
        note = ClientNote.objects.create(
            client=client,
            author=actor,
            body=body,
            visibility=ClientNote.Visibility.INTERNAL,
        )
        record_client_activity(
            client=client,
            actor=actor,
            action="client.note_added",
            summary="Internal note added.",
            metadata={"note_id": str(note.id)},
            request=request,
        )
    return note


def delete_note(
    *,
    actor: User,
    client_id: object,
    note_id: object,
    request: HttpRequest | None = None,
) -> None:
    _assert_team_admin(actor)
    client = get_client(client_id)
    note = get_note(client_id=client.id, note_id=note_id)
    note_pk = note.id
    with transaction.atomic():
        note.delete()
        record_client_activity(
            client=client,
            actor=actor,
            action="client.note_removed",
            summary="Internal note removed.",
            metadata={"note_id": str(note_pk)},
            request=request,
        )
