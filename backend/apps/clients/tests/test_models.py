import pytest

from apps.clients.models import Client, ClientActivity, ClientContact

pytestmark = pytest.mark.django_db


def test_client_defaults():
    client = Client.objects.create(name="Solo Developer")

    assert client.client_type == Client.ClientType.BUSINESS
    assert client.status == Client.Status.PROSPECT
    assert client.display_name == "Solo Developer"


def test_client_str_prefers_organization_name():
    client = Client.objects.create(name="Jane Doe", organization_name="Doe Studio")

    assert str(client) == "Doe Studio"
    assert client.display_name == "Doe Studio"


def test_contact_ordering_puts_primary_first():
    client = Client.objects.create(name="Acme")
    ClientContact.objects.create(client=client, name="Zed")
    ClientContact.objects.create(client=client, name="Amy", is_primary=True)
    ClientContact.objects.create(client=client, name="Bob")

    names = [contact.name for contact in client.contacts.all()]

    assert names == ["Amy", "Bob", "Zed"]


def test_activity_metadata_defaults_to_empty_dict():
    client = Client.objects.create(name="Acme")
    activity = ClientActivity.objects.create(client=client, action="client.created")

    assert activity.metadata == {}
    assert str(activity).startswith("client.created")
