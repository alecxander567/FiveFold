import pytest

from apps.audit.models import AuditEvent
from apps.audit.services import record_audit_event

pytestmark = pytest.mark.django_db

LIST_URL = "/api/v1/audit/events/"


def _event(actor, action="member.approved", target_type="member", target_id="1"):
    return record_audit_event(
        action=action,
        target_type=target_type,
        target_id=target_id,
        actor=actor,
        before={"approval_status": "pending"},
        after={"approval_status": "approved"},
        request=None,
    )


def test_audit_endpoints_require_admin_or_co_admin(api_client, admin_user, member_user):
    _event(admin_user)

    assert api_client.get(LIST_URL).status_code in (401, 403)

    api_client.force_authenticate(user=member_user)
    assert api_client.get(LIST_URL).status_code == 403

    api_client.force_authenticate(user=admin_user)
    response = api_client.get(LIST_URL)
    assert response.status_code == 200
    assert response.json()["count"] == 1


def test_co_admin_can_read_audit_logs(api_client, co_admin_user, admin_user):
    _event(admin_user)
    api_client.force_authenticate(user=co_admin_user)
    assert api_client.get(LIST_URL).status_code == 200


def test_audit_list_filters_and_serializes_safe_fields(api_client, admin_user):
    first = _event(admin_user, action="finance.expense_created", target_type="finance_expense")
    _event(admin_user, action="member.role_changed", target_type="member")

    api_client.force_authenticate(user=admin_user)
    filtered = api_client.get(f"{LIST_URL}?action=finance.expense_created")
    assert filtered.status_code == 200
    data = filtered.json()
    assert data["count"] == 1
    item = data["results"][0]
    assert set(item) == {
        "id",
        "actor",
        "actor_email",
        "action",
        "target_type",
        "target_id",
        "before_json",
        "after_json",
        "request_id",
        "ip_address",
        "created_at",
    }
    assert item["actor_email"] == "admin@example.com"
    assert item["action"] == "finance.expense_created"

    by_target = api_client.get(f"{LIST_URL}?target_type=member")
    assert by_target.json()["count"] == 1

    searched = api_client.get(f"{LIST_URL}?search=role_changed")
    assert searched.json()["count"] == 1
    assert searched.json()["results"][0]["action"] == "member.role_changed"

    invalid_actor = api_client.get(f"{LIST_URL}?actor=not-a-uuid")
    assert invalid_actor.json()["count"] == 0

    detail = api_client.get(f"{LIST_URL}{first.id}/")
    assert detail.status_code == 200
    assert detail.json()["action"] == "finance.expense_created"

    missing = api_client.get(f"{LIST_URL}00000000-0000-0000-0000-000000000000/")
    assert missing.status_code == 404


def test_audit_events_are_read_only_via_api(api_client, admin_user):
    event = _event(admin_user)
    api_client.force_authenticate(user=admin_user)
    assert api_client.post(LIST_URL, {}, format="json").status_code == 405
    assert api_client.patch(f"{LIST_URL}{event.id}/", {}, format="json").status_code == 405
    assert api_client.delete(f"{LIST_URL}{event.id}/").status_code == 405
    assert AuditEvent.objects.count() == 1
