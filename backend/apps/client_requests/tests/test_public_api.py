from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.models import User
from apps.client_requests.models import Submission
from apps.client_requests.services.link_service import create_form_link, revoke_form_link
from apps.client_requests.tests.conftest import (
    valid_answers,
    valid_submission_payload,
)
from apps.notifications.models import EmailDelivery, Notification

pytestmark = pytest.mark.django_db

SITE_FORM_URL = "/api/v1/public/request-forms/site/"
SITE_SUBMIT_URL = "/api/v1/public/request-forms/site/submit/"


def _link_url(token: str) -> str:
    return f"/api/v1/public/request-forms/{token}/"


def _link_submit_url(token: str) -> str:
    return f"/api/v1/public/request-forms/{token}/submit/"


# --- Site form ----------------------------------------------------------------------


def test_public_site_form_returns_allowlisted_schema(api_client):
    response = api_client.get(SITE_FORM_URL)

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"title", "description", "questions"}
    assert data["title"]
    keys = [question["key"] for question in data["questions"]]
    assert keys[:3] == ["project_type", "features", "project_details"]
    for question in data["questions"]:
        assert set(question) == {
            "key",
            "label",
            "help_text",
            "question_type",
            "is_required",
            "position",
            "options",
            "validation",
        }
        assert "id" not in question
    features = next(q for q in data["questions"] if q["key"] == "features")
    assert features["is_required"] is False
    assert features["question_type"] == "multiple_choice"
    assert any(option["description"] for option in features["options"])
    # No internal UUIDs leak in the public payload.
    assert "-" not in data["questions"][0].get("id", "")


def test_public_site_form_returns_404_when_no_active_template(api_client, seeded_template):
    seeded_template.is_active = False
    seeded_template.save(update_fields=["is_active"])
    assert api_client.get(SITE_FORM_URL).status_code == 404


# --- Site submission ----------------------------------------------------------------


def test_anonymous_site_submission_creates_submission_and_alerts(api_client, admin_user):
    user_count = User.objects.count()
    payload = valid_submission_payload()

    response = api_client.post(SITE_SUBMIT_URL, payload, format="json")

    assert response.status_code == 201
    assert set(response.json()) == {"status", "message"}
    assert Submission.objects.count() == 1
    assert User.objects.count() == user_count
    assert Notification.objects.filter(event_type="client_request.submitted").exists()
    assert EmailDelivery.objects.filter(template_key="client_request_submitted").exists()
    # Public response exposes no internal identifiers.
    assert Submission.objects.first().id.hex not in str(response.json()).replace("-", "")


def test_site_submission_validation_errors(api_client):
    missing_required = api_client.post(
        SITE_SUBMIT_URL,
        {**valid_submission_payload(), "answers": valid_answers(project_details="")},
        format="json",
    )
    bad_email = api_client.post(
        SITE_SUBMIT_URL,
        {**valid_submission_payload(), "submitted_email": "not-an-email"},
        format="json",
    )
    malformed_answers = api_client.post(
        SITE_SUBMIT_URL,
        {**valid_submission_payload(), "answers": "not-an-object"},
        format="json",
    )
    bad_choice = api_client.post(
        SITE_SUBMIT_URL,
        {**valid_submission_payload(), "answers": valid_answers(project_type="nope")},
        format="json",
    )
    assert missing_required.status_code == 400
    assert bad_email.status_code == 400
    assert malformed_answers.status_code == 400
    assert bad_choice.status_code == 400
    assert Submission.objects.count() == 0


def test_site_submission_allows_optional_answers_to_be_blank(api_client):
    response = api_client.post(
        SITE_SUBMIT_URL,
        {
            "submitted_name": "Minimal Client",
            "submitted_email": "minimal@prospect.test",
            "answers": {
                "project_type": "other",
                "project_details": "Just an idea.",
            },
        },
        format="json",
    )
    assert response.status_code == 201
    submission = Submission.objects.get()
    assert submission.answers.count() == 2


# --- Generated links ----------------------------------------------------------------


def test_link_form_and_single_use_submission(api_client, admin_user, seeded_version, client_record):
    link, token = create_form_link(
        actor=admin_user,
        client=client_record,
        template_version=seeded_version,
    )

    form = api_client.get(_link_url(token))
    assert form.status_code == 200
    data = form.json()
    assert data["prepared_for"] == "Acme Corporation"
    assert "expires_at" in data
    assert "id" not in data

    submit = api_client.post(_link_submit_url(token), valid_submission_payload(), format="json")
    assert submit.status_code == 201
    submission = Submission.objects.get()
    assert submission.client_id == client_record.id
    assert submission.form_link_id == link.id

    used = api_client.post(_link_submit_url(token), valid_submission_payload(), format="json")
    assert used.status_code == 410
    unavailable = api_client.get(_link_url(token))
    assert unavailable.status_code == 410
    assert Submission.objects.count() == 1


def test_link_form_rejects_invalid_expired_and_revoked_tokens(
    api_client, admin_user, seeded_version
):
    assert api_client.get(_link_url("unknown-token")).status_code == 404
    unknown_submit = api_client.post(
        _link_submit_url("unknown-token"),
        valid_submission_payload(),
        format="json",
    )
    assert unknown_submit.status_code == 404

    expired_link, expired_token = create_form_link(
        actor=admin_user,
        template_version=seeded_version,
        expires_at=timezone.now() + timedelta(minutes=5),
    )
    from apps.client_requests.models import FormLink

    FormLink.objects.filter(pk=expired_link.pk).update(
        expires_at=timezone.now() - timedelta(days=1)
    )
    assert api_client.get(_link_url(expired_token)).status_code == 410
    assert (
        api_client.post(
            _link_submit_url(expired_token), valid_submission_payload(), format="json"
        ).status_code
        == 410
    )

    revoked_link, revoked_token = create_form_link(
        actor=admin_user,
        template_version=seeded_version,
    )
    revoke_form_link(actor=admin_user, link_id=revoked_link.id)
    assert api_client.get(_link_url(revoked_token)).status_code == 410
    assert (
        api_client.post(
            _link_submit_url(revoked_token), valid_submission_payload(), format="json"
        ).status_code
        == 410
    )
    assert Submission.objects.count() == 0


def test_public_link_submission_rejects_malformed_answers(api_client, admin_user, seeded_version):
    _link, token = create_form_link(actor=admin_user, template_version=seeded_version)

    response = api_client.post(
        _link_submit_url(token),
        {**valid_submission_payload(), "answers": valid_answers(features=["bogus"])},
        format="json",
    )
    assert response.status_code == 400
    assert Submission.objects.count() == 0


def test_public_submission_is_rate_limited(api_client, monkeypatch):
    monkeypatch.setattr(
        ScopedRateThrottle,
        "THROTTLE_RATES",
        {"auth": None, "public": "2/minute"},
    )
    cache.clear()
    payload = valid_submission_payload()
    first = api_client.post(SITE_SUBMIT_URL, payload, format="json")
    second = api_client.post(SITE_SUBMIT_URL, payload, format="json")
    third = api_client.post(SITE_SUBMIT_URL, payload, format="json")
    cache.clear()
    assert first.status_code == 201
    assert second.status_code == 201
    assert third.status_code == 429
