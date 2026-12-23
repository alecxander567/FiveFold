import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.clients.models import Client
from apps.clients.services.client_service import create_client

pytestmark = pytest.mark.django_db

CLIENTS_URL = "/api/v1/clients/"


def _create(client_admin, name="Acme", **overrides):
    data = {"name": name, **overrides}
    return create_client(actor=client_admin, data=data)


# --- Client list/detail ---------------------------------------------------------------


def test_member_can_list_and_read_clients(api_client, member_user, client_record):
    api_client.force_authenticate(user=member_user)

    list_response = api_client.get(CLIENTS_URL)
    detail_response = api_client.get(f"{CLIENTS_URL}{client_record.id}/")

    assert list_response.status_code == 200
    assert list_response.json()["count"] == 1
    assert detail_response.status_code == 200
    assert detail_response.json()["name"] == "Acme Corp"
    assert "notes" not in detail_response.json()


def test_member_cannot_create_or_modify_clients(api_client, member_user, client_record):
    api_client.force_authenticate(user=member_user)

    create_response = api_client.post(CLIENTS_URL, {"name": "Nope"}, format="json")
    patch_response = api_client.patch(
        f"{CLIENTS_URL}{client_record.id}/", {"name": "Changed"}, format="json"
    )
    delete_response = api_client.delete(f"{CLIENTS_URL}{client_record.id}/")

    assert create_response.status_code == 403
    assert patch_response.status_code == 403
    assert delete_response.status_code == 403


def test_admin_creates_client(api_client, admin_user):
    api_client.force_authenticate(user=admin_user)

    response = api_client.post(
        CLIENTS_URL,
        {"name": "Beta LLC", "organization_name": "Beta", "primary_email": "hi@beta.test"},
        format="json",
    )

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Beta LLC"
    assert data["status"] == Client.Status.PROSPECT
    assert data["contacts"] == []


def test_co_admin_creates_client(api_client, co_admin_user):
    api_client.force_authenticate(user=co_admin_user)

    response = api_client.post(CLIENTS_URL, {"name": "Gamma"}, format="json")

    assert response.status_code == 201


def test_duplicate_is_rejected_then_accepted_with_flag(api_client, admin_user):
    _create(admin_user, primary_email="dup@acme.test")
    api_client.force_authenticate(user=admin_user)

    rejected = api_client.post(
        CLIENTS_URL, {"name": "Other", "primary_email": "DUP@acme.test"}, format="json"
    )
    accepted = api_client.post(
        CLIENTS_URL,
        {"name": "Other", "primary_email": "DUP@acme.test", "confirm_duplicate": True},
        format="json",
    )

    assert rejected.status_code == 409
    assert accepted.status_code == 201


def test_duplicate_check_endpoint(api_client, member_user, client_record):
    api_client.force_authenticate(user=member_user)

    response = api_client.get(f"{CLIENTS_URL}check-duplicate/?email=hello@acme.test")

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["results"][0]["id"] == str(client_record.id)


def test_client_search_and_filters(api_client, member_user, admin_user):
    _create(admin_user, name="Alpha", status=Client.Status.ACTIVE, industry="Finance")
    _create(admin_user, name="Beta", status=Client.Status.PROSPECT, industry="Retail")
    api_client.force_authenticate(user=member_user)

    search = api_client.get(f"{CLIENTS_URL}?search=Alpha")
    filtered = api_client.get(f"{CLIENTS_URL}?status=prospect")

    assert [row["name"] for row in search.json()["results"]] == ["Alpha"]
    assert [row["name"] for row in filtered.json()["results"]] == ["Beta"]


def test_client_service_type_filter(api_client, member_user, admin_user):
    _create(admin_user, name="Site Co", service_type=Client.ServiceType.WEBSITE)
    _create(admin_user, name="App Co", service_type=Client.ServiceType.MOBILE_APP)
    api_client.force_authenticate(user=member_user)

    response = api_client.get(f"{CLIENTS_URL}?service_type=website")

    assert [row["name"] for row in response.json()["results"]] == ["Site Co"]
    assert response.json()["results"][0]["service_type"] == "website"


def test_client_list_pagination(api_client, member_user, admin_user):
    Client.objects.bulk_create([Client(name=f"Client {index}") for index in range(25)])
    api_client.force_authenticate(user=member_user)

    first_page = api_client.get(CLIENTS_URL)
    second_page = api_client.get(f"{CLIENTS_URL}?page=2")

    assert first_page.json()["count"] == 25
    assert len(first_page.json()["results"]) == 20
    assert len(second_page.json()["results"]) == 5


def test_client_list_query_count_does_not_grow(api_client, member_user):
    Client.objects.bulk_create([Client(name=f"Client {index}") for index in range(2)])
    api_client.force_authenticate(user=member_user)

    def query_count() -> int:
        with CaptureQueriesContext(connection) as captured:
            response = api_client.get(CLIENTS_URL)
        assert response.status_code == 200
        return len(captured)

    small = query_count()
    Client.objects.bulk_create([Client(name=f"More {index}") for index in range(8)])
    large = query_count()

    assert small == large


def test_client_delete_archives(api_client, admin_user, client_record):
    api_client.force_authenticate(user=admin_user)

    response = api_client.delete(f"{CLIENTS_URL}{client_record.id}/")

    client_record.refresh_from_db()
    assert response.status_code == 204
    assert client_record.status == Client.Status.ARCHIVED


# --- Contacts ------------------------------------------------------------------------


def test_contact_crud_permissions(api_client, member_user, admin_user, client_record):
    contacts_url = f"{CLIENTS_URL}{client_record.id}/contacts/"
    api_client.force_authenticate(user=admin_user)
    created = api_client.post(
        contacts_url, {"name": "Jane", "email": "JANE@acme.test", "is_primary": True}, format="json"
    )
    assert created.status_code == 201
    contact_id = created.json()["id"]

    api_client.force_authenticate(user=member_user)
    member_list = api_client.get(contacts_url)
    member_create = api_client.post(contacts_url, {"name": "Nope"}, format="json")
    assert member_list.status_code == 200
    assert len(member_list.json()) == 1
    assert member_create.status_code == 403

    api_client.force_authenticate(user=admin_user)
    patched = api_client.patch(f"{contacts_url}{contact_id}/", {"role": "CTO"}, format="json")
    deleted = api_client.delete(f"{contacts_url}{contact_id}/")
    assert patched.status_code == 200
    assert patched.json()["role"] == "CTO"
    assert deleted.status_code == 204


# --- Internal notes ------------------------------------------------------------------


def test_notes_are_admin_only_and_absent_from_client_detail(
    api_client, member_user, admin_user, client_record
):
    notes_url = f"{CLIENTS_URL}{client_record.id}/notes/"
    api_client.force_authenticate(user=admin_user)
    created = api_client.post(notes_url, {"body": "Private context."}, format="json")
    assert created.status_code == 201

    member_notes = api_client
    api_client.force_authenticate(user=member_user)
    assert member_notes.get(notes_url).status_code == 403
    assert "notes" not in member_notes.get(f"{CLIENTS_URL}{client_record.id}/").json()

    api_client.force_authenticate(user=admin_user)
    admin_notes = api_client.get(notes_url)
    assert admin_notes.status_code == 200
    assert admin_notes.json()[0]["body"] == "Private context."


# --- Activity ------------------------------------------------------------------------


def test_activity_endpoint_lists_client_events(api_client, member_user, client_record):
    api_client.force_authenticate(user=member_user)

    response = api_client.get(f"{CLIENTS_URL}{client_record.id}/activity/")

    assert response.status_code == 200
    actions = [row["action"] for row in response.json()["results"]]
    assert "client.created" in actions
