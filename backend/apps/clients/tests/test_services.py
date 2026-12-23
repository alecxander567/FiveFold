import pytest

from apps.clients.models import Client, ClientActivity, ClientContact, ClientNote
from apps.clients.services.client_service import (
    archive_client,
    create_client,
    find_potential_duplicates,
    update_client,
)
from apps.clients.services.contact_service import (
    create_contact,
    delete_contact,
    update_contact,
)
from apps.clients.services.note_service import create_note, delete_note
from common.exceptions import ConflictError, NotFoundError

pytestmark = pytest.mark.django_db


def test_create_client_normalizes_email_and_records_activity(admin_user):
    client = create_client(
        actor=admin_user,
        data={"name": "Acme", "primary_email": "  HELLO@ACME.TEST "},
    )

    assert client.primary_email == "hello@acme.test"
    activity = ClientActivity.objects.get(client=client)
    assert activity.action == "client.created"
    assert activity.actor == admin_user


def test_create_client_requires_member_role(member_user):
    from common.exceptions import PermissionDeniedError

    with pytest.raises(PermissionDeniedError):
        create_client(actor=member_user, data={"name": "Acme"})


def test_duplicate_client_is_rejected_unless_confirmed(admin_user):
    create_client(actor=admin_user, data={"name": "Acme", "primary_email": "ops@acme.test"})

    with pytest.raises(ConflictError):
        create_client(actor=admin_user, data={"name": "Acme 2", "primary_email": "OPS@acme.test"})

    second = create_client(
        actor=admin_user,
        data={"name": "Acme 2", "primary_email": "OPS@acme.test"},
        confirm_duplicate=True,
    )
    assert second.pk is not None
    assert Client.objects.count() == 2


def test_find_duplicates_can_exclude_self(admin_user):
    client = create_client(
        actor=admin_user,
        data={"name": "Acme", "primary_email": "ops@acme.test"},
    )

    assert find_potential_duplicates(email="ops@acme.test").count() == 1
    assert find_potential_duplicates(email="ops@acme.test", exclude_id=client.id).count() == 0


def test_update_client_records_status_change(admin_user, client_record):
    update_client(
        actor=admin_user,
        client_id=client_record.id,
        data={"status": Client.Status.ACTIVE},
    )

    client_record.refresh_from_db()
    assert client_record.status == Client.Status.ACTIVE
    assert ClientActivity.objects.filter(
        client=client_record, action="client.status_changed"
    ).exists()


def test_update_client_uses_last_status_for_summary(admin_user, client_record):
    update_client(
        actor=admin_user,
        client_id=client_record.id,
        data={"status": Client.Status.ACTIVE, "industry": "Fintech"},
    )

    activity = ClientActivity.objects.filter(
        client=client_record, action="client.status_changed"
    ).get()
    assert activity.metadata == {"before": Client.Status.PROSPECT, "after": Client.Status.ACTIVE}


def test_archive_client_is_soft_delete(admin_user, client_record):
    archive_client(actor=admin_user, client_id=client_record.id)

    client_record.refresh_from_db()
    assert client_record.status == Client.Status.ARCHIVED
    assert Client.objects.filter(pk=client_record.id).exists()


def test_only_one_primary_contact(admin_user, client_record):
    first = create_contact(
        actor=admin_user,
        client_id=client_record.id,
        data={"name": "First", "is_primary": True},
    )
    second = create_contact(
        actor=admin_user,
        client_id=client_record.id,
        data={"name": "Second", "is_primary": True},
    )

    first.refresh_from_db()
    assert first.is_primary is False
    assert second.is_primary is True


def test_contact_update_and_delete_record_activity(admin_user, client_record):
    contact = create_contact(actor=admin_user, client_id=client_record.id, data={"name": "Jane"})
    update_contact(
        actor=admin_user,
        client_id=client_record.id,
        contact_id=contact.id,
        data={"role": "CTO"},
    )
    delete_contact(actor=admin_user, client_id=client_record.id, contact_id=contact.id)

    assert not ClientContact.objects.filter(pk=contact.id).exists()
    actions = set(
        ClientActivity.objects.filter(client=client_record).values_list("action", flat=True)
    )
    assert {"client.contact_added", "client.contact_updated", "client.contact_removed"} <= actions


def test_note_create_and_delete(admin_user, client_record):
    note = create_note(
        actor=admin_user,
        client_id=client_record.id,
        data={"body": "Prefers email over calls."},
    )
    assert ClientNote.objects.filter(pk=note.id).exists()

    delete_note(actor=admin_user, client_id=client_record.id, note_id=note.id)
    assert not ClientNote.objects.filter(pk=note.id).exists()


def test_note_requires_existing_client(admin_user):
    with pytest.raises(NotFoundError):
        create_note(
            actor=admin_user,
            client_id="00000000-0000-0000-0000-000000000000",
            data={"body": "x"},
        )
