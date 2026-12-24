from datetime import timedelta

import pytest
from django.utils import timezone

from apps.client_requests.models import FormLink, Submission
from apps.client_requests.services.submission_service import (
    accept_submission,
    submit_request_form,
)
from apps.client_requests.tests.conftest import (
    custom_template_payload,
    valid_answers,
    valid_submission_payload,
)
from apps.projects.models import Project

pytestmark = pytest.mark.django_db

TEMPLATES_URL = "/api/v1/client-request-templates/"
LINKS_URL = "/api/v1/client-request-links/"
SUBMISSIONS_URL = "/api/v1/client-requests/submissions/"


def _website_submission(**overrides) -> Submission:
    payload = valid_submission_payload(**overrides)
    return submit_request_form(
        raw_token=None,
        submitted_name=payload["submitted_name"],
        submitted_email=payload["submitted_email"],
        submitted_phone=payload["submitted_phone"],
        answers=payload["answers"],
    )


# --- Templates API ------------------------------------------------------------------


def test_template_permissions_and_crud(api_client, admin_user, co_admin_user, member_user):
    api_client.force_authenticate(user=member_user)
    assert api_client.get(TEMPLATES_URL).status_code == 200
    denied_create = api_client.post(
        TEMPLATES_URL,
        {"name": "Nope", "questions": custom_template_payload()["questions"]},
        format="json",
    )
    assert denied_create.status_code == 403

    api_client.force_authenticate(user=admin_user)
    created = api_client.post(
        TEMPLATES_URL,
        {
            "name": "Custom Intake",
            "questions": custom_template_payload()["questions"],
        },
        format="json",
    )
    assert created.status_code == 201
    data = created.json()
    assert data["latest_version_number"] == 1
    assert len(data["versions"][0]["questions"]) == 4
    template_id = data["id"]

    api_client.force_authenticate(user=co_admin_user)
    new_version = api_client.post(
        f"{TEMPLATES_URL}{template_id}/versions/",
        {
            "questions": [
                {
                    "key": "details",
                    "label": "Details",
                    "question_type": "long_text",
                }
            ]
        },
        format="json",
    )
    assert new_version.status_code == 201
    assert new_version.json()["version_number"] == 2

    api_client.force_authenticate(user=member_user)
    denied_version = api_client.post(
        f"{TEMPLATES_URL}{template_id}/versions/",
        {"questions": [{"key": "x", "label": "X", "question_type": "short_text"}]},
        format="json",
    )
    assert denied_version.status_code == 403


def test_template_choice_question_requires_options(api_client, admin_user):
    api_client.force_authenticate(user=admin_user)
    response = api_client.post(
        TEMPLATES_URL,
        {
            "name": "Broken",
            "questions": [
                {
                    "key": "type",
                    "label": "Type",
                    "question_type": "single_choice",
                }
            ],
        },
        format="json",
    )
    assert response.status_code == 400


# --- Links API ----------------------------------------------------------------------


def test_links_are_admin_only_and_raw_token_is_shown_once(
    api_client, admin_user, co_admin_user, member_user, seeded_version, client_record
):
    api_client.force_authenticate(user=member_user)
    assert api_client.get(LINKS_URL).status_code == 403
    assert (
        api_client.post(
            LINKS_URL,
            {"template_version": str(seeded_version.id)},
            format="json",
        ).status_code
        == 403
    )

    api_client.force_authenticate(user=admin_user)
    created = api_client.post(
        LINKS_URL,
        {"client": str(client_record.id), "expires_in_days": 7, "max_submissions": 2},
        format="json",
    )
    assert created.status_code == 201
    data = created.json()
    assert data["client_name"] == "Acme Corporation"
    assert data["token"]
    assert "/request/" in data["url"]
    assert data["token"] in data["url"]
    assert data["max_submissions"] == 2
    assert data["status"] == FormLink.Status.ACTIVE
    link_id = data["id"]

    listing = api_client.get(LINKS_URL)
    assert listing.status_code == 200
    row = listing.json()["results"][0]
    assert "token" not in row
    assert "token_hash" not in row
    assert "token_hash" not in str(row)

    api_client.force_authenticate(user=member_user)
    assert api_client.post(f"{LINKS_URL}{link_id}/revoke/").status_code == 403

    api_client.force_authenticate(user=co_admin_user)
    revoked = api_client.post(f"{LINKS_URL}{link_id}/revoke/")
    assert revoked.status_code == 200
    assert revoked.json()["status"] == FormLink.Status.REVOKED


def test_link_rejects_bad_policy_input(api_client, admin_user, seeded_version):
    api_client.force_authenticate(user=admin_user)
    assert (
        api_client.post(
            LINKS_URL,
            {"template_version": str(seeded_version.id), "max_submissions": 0},
            format="json",
        ).status_code
        == 400
    )
    past = (timezone.now() - timedelta(hours=1)).isoformat()
    assert (
        api_client.post(
            LINKS_URL,
            {"template_version": str(seeded_version.id), "expires_at": past},
            format="json",
        ).status_code
        == 400
    )
    assert (
        api_client.post(
            LINKS_URL,
            {"template_version": str(seeded_version.id), "max_submissions": None},
            format="json",
        ).status_code
        == 201
    )


# --- Submissions API ----------------------------------------------------------------


def test_submissions_read_permissions_and_review_actions(
    api_client, admin_user, co_admin_user, member_user, pending_user
):
    submission = _website_submission()

    api_client.force_authenticate(user=pending_user)
    assert api_client.get(SUBMISSIONS_URL).status_code == 403

    api_client.force_authenticate(user=member_user)
    listing = api_client.get(SUBMISSIONS_URL)
    assert listing.status_code == 200
    assert listing.json()["count"] == 1
    detail = api_client.get(f"{SUBMISSIONS_URL}{submission.id}/")
    assert detail.status_code == 200
    body = detail.json()
    assert body["source"] == "website"
    assert {answer["question_key"] for answer in body["answers"]} >= {
        "project_type",
        "project_details",
    }
    for action in ("reviewing", "clarify", "decline", "accept", "convert"):
        assert api_client.post(f"{SUBMISSIONS_URL}{submission.id}/{action}/").status_code == 403

    api_client.force_authenticate(user=admin_user)
    assert api_client.post(f"{SUBMISSIONS_URL}{submission.id}/reviewing/").status_code == 200
    assert (
        api_client.post(
            f"{SUBMISSIONS_URL}{submission.id}/clarify/",
            {"review_notes": "Which pages?"},
            format="json",
        ).json()["status"]
        == Submission.Status.NEEDS_CLARIFICATION
    )

    api_client.force_authenticate(user=co_admin_user)
    accepted = api_client.post(
        f"{SUBMISSIONS_URL}{submission.id}/accept/",
        {"review_notes": "Looks good."},
        format="json",
    )
    assert accepted.status_code == 200
    accepted_data = accepted.json()
    assert accepted_data["status"] == Submission.Status.ACCEPTED
    assert accepted_data["client"] is not None
    assert accepted_data["client_name"] == "Jane Prospect"


def test_submission_accept_duplicate_conflict_via_api(api_client, admin_user):
    first = _website_submission()
    second = _website_submission()
    api_client.force_authenticate(user=admin_user)
    assert api_client.post(f"{SUBMISSIONS_URL}{first.id}/accept/").status_code == 200

    conflict = api_client.post(f"{SUBMISSIONS_URL}{second.id}/accept/")
    assert conflict.status_code == 409
    second.refresh_from_db()
    assert second.status == Submission.Status.NEW

    ok = api_client.post(
        f"{SUBMISSIONS_URL}{second.id}/accept/",
        {"confirm_duplicate": True},
        format="json",
    )
    assert ok.status_code == 200


def test_submission_filters_and_search(api_client, admin_user, member_user):
    first = _website_submission()
    second = _website_submission(
        submitted_name="Other Person",
        submitted_email="other@prospect.test",
        answers=valid_answers(project_type="software"),
    )
    accept_submission(actor=admin_user, submission_id=second.id)

    api_client.force_authenticate(user=member_user)
    by_status = api_client.get(f"{SUBMISSIONS_URL}?status=accepted")
    by_search = api_client.get(f"{SUBMISSIONS_URL}?search=Jane")
    by_source = api_client.get(f"{SUBMISSIONS_URL}?source=website")

    assert [row["id"] for row in by_status.json()["results"]] == [str(second.id)]
    assert [row["id"] for row in by_search.json()["results"]] == [str(first.id)]
    assert by_source.json()["count"] == 2


def test_convert_endpoint_creates_project_once(api_client, admin_user, member_user):
    submission = _website_submission()
    accept_submission(actor=admin_user, submission_id=submission.id)

    api_client.force_authenticate(user=member_user)
    assert api_client.post(f"{SUBMISSIONS_URL}{submission.id}/convert/").status_code == 403

    api_client.force_authenticate(user=admin_user)
    converted = api_client.post(
        f"{SUBMISSIONS_URL}{submission.id}/convert/",
        {"name": "New Website Build"},
        format="json",
    )
    assert converted.status_code == 201
    project = converted.json()
    assert project["name"] == "New Website Build"
    assert project["source_submission"] == str(submission.id)
    assert project["status"] == Project.Status.DRAFT
    assert Project.objects.filter(source_submission=submission).count() == 1

    again = api_client.post(f"{SUBMISSIONS_URL}{submission.id}/convert/")
    assert again.status_code == 409
    assert Project.objects.count() == 1

    detail = api_client.get(f"{SUBMISSIONS_URL}{submission.id}/")
    assert detail.json()["status"] == Submission.Status.CONVERTED
    assert detail.json()["converted_project"] == project["id"]


def test_convert_requires_accepted_submission(api_client, admin_user):
    submission = _website_submission()
    api_client.force_authenticate(user=admin_user)
    response = api_client.post(f"{SUBMISSIONS_URL}{submission.id}/convert/")
    assert response.status_code == 400


def test_review_action_on_missing_submission_returns_404(api_client, admin_user):
    api_client.force_authenticate(user=admin_user)
    missing = "00000000-0000-0000-0000-000000000000"
    assert api_client.post(f"{SUBMISSIONS_URL}{missing}/decline/").status_code == 404
    assert api_client.get(f"{SUBMISSIONS_URL}{missing}/").status_code == 404
