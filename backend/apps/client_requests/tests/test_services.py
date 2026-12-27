from datetime import timedelta

import pytest
from django.core import mail
from django.test import override_settings
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.client_requests.models import Answer, FormLink, RequestTemplate, Submission
from apps.client_requests.services.link_service import (
    create_form_link,
    hash_token,
    revoke_form_link,
)
from apps.client_requests.services.submission_service import (
    accept_submission,
    decline_submission,
    request_clarification,
    start_review,
    submit_request_form,
)
from apps.client_requests.services.template_service import (
    create_template,
    create_template_version,
)
from apps.client_requests.tests.conftest import (
    custom_template_payload,
    valid_answers,
    valid_submission_payload,
)
from apps.clients.models import Client
from common.exceptions import (
    ConflictError,
    DomainError,
    LinkUnavailableError,
    NotFoundError,
    PermissionDeniedError,
)

pytestmark = pytest.mark.django_db


# --- Templates and versions ---------------------------------------------------------


def test_create_template_with_questions_and_new_version_copies_them(admin_user):
    template = create_template(
        actor=admin_user,
        data=custom_template_payload(),
        questions=custom_template_payload()["questions"],
    )
    first = template.versions.get(version_number=1)
    assert first.questions.count() == 4

    second = create_template_version(actor=admin_user, template_id=template.id)
    assert second.version_number == 2
    assert second.questions.count() == 4
    assert set(second.questions.values_list("key", flat=True)) == {
        "company",
        "services",
        "urgent",
        "notes",
    }
    # The older version keeps its own unchanged question rows.
    assert first.questions.count() == 4


def test_template_services_require_team_admin(member_user):
    with pytest.raises(PermissionDeniedError):
        create_template(actor=member_user, data={"name": "Nope"}, questions=None)
    with pytest.raises(PermissionDeniedError):
        create_template_version(actor=member_user, template_id="missing")


def test_create_template_is_default_clears_other_default(admin_user, seeded_template):
    new_template = create_template(
        actor=admin_user,
        data={"name": "New Default", "is_default": True},
        questions=custom_template_payload()["questions"],
    )
    seeded_template.refresh_from_db()
    assert seeded_template.is_default is False
    assert new_template.is_default is True


def test_template_version_requires_questions(admin_user):
    template = create_template(actor=admin_user, data={"name": "Empty"}, questions=None)
    with pytest.raises(DomainError):
        create_template_version(actor=admin_user, template_id=template.id)


# --- Form links ---------------------------------------------------------------------


def test_create_link_stores_only_hash_and_reports_audit(admin_user, seeded_version):
    link, raw_token = create_form_link(actor=admin_user, template_version=seeded_version)

    assert raw_token
    assert link.token_hash == hash_token(raw_token)
    assert raw_token not in link.token_hash
    assert link.max_submissions == 1
    assert link.status == FormLink.Status.ACTIVE
    assert link.submission_count == 0
    assert AuditEvent.objects.filter(action="client_request.link_created").exists()
    assert raw_token not in str(AuditEvent.objects.values_list("after_json", flat=True))


def test_create_link_requires_admin_and_valid_policy(member_user, admin_user, seeded_version):
    with pytest.raises(PermissionDeniedError):
        create_form_link(actor=member_user, template_version=seeded_version)
    with pytest.raises(DomainError):
        create_form_link(
            actor=admin_user,
            template_version=seeded_version,
            expires_at=timezone.now() - timedelta(hours=1),
        )
    with pytest.raises(DomainError):
        create_form_link(actor=admin_user, template_version=seeded_version, max_submissions=0)


def test_link_token_is_not_stored_anywhere_else(admin_user, seeded_version):
    _link, raw_token = create_form_link(actor=admin_user, template_version=seeded_version)
    for link in FormLink.objects.all():
        for field in link._meta.fields:
            value = getattr(link, field.attname)
            assert str(value) != raw_token


# --- Public submission validation and fan-out ---------------------------------------


def test_submit_website_form_creates_submission_answers_and_team_alerts(
    admin_user, co_admin_user, member_user, seeded_version
):
    from apps.accounts.models import MemberProfile
    from apps.accounts.tests.conftest import create_test_user
    from apps.notifications.models import EmailDelivery, Notification

    pending = create_test_user(
        "pending@example.com",
        approval_status=MemberProfile.ApprovalStatus.PENDING,
    )
    inactive = create_test_user("inactive@example.com", is_active=False)

    submission = submit_request_form(
        raw_token=None,
        submitted_name="Jane Prospect",
        submitted_email="JANE@prospect.test",
        submitted_phone="0917-111-2222",
        answers=valid_answers(),
    )

    assert submission.status == Submission.Status.NEW
    assert submission.form_link is None
    assert submission.submitted_email == "jane@prospect.test"
    assert submission.answers.count() == len(valid_answers())
    details = submission.answers.get(question_key="project_details")
    assert details.question_label == "Project Details"
    assert "company website" in details.answer_json

    recipients = set(Notification.objects.values_list("recipient__email", flat=True))
    assert recipients == {
        admin_user.email,
        co_admin_user.email,
        member_user.email,
    }
    assert pending.email not in recipients
    assert inactive.email not in recipients
    assert EmailDelivery.objects.count() == 3
    assert set(EmailDelivery.objects.values_list("recipient_email", flat=True)) == recipients
    assert AuditEvent.objects.filter(action="client_request.submission_received").exists()
    # No client account is created for a submission.
    assert not Client.objects.filter(primary_email="jane@prospect.test").exists()


@override_settings(PROJECT_REQUIREMENTS_EMAIL="owner@example.com")
def test_submission_emails_full_requirements_to_configured_recipient(admin_user):
    from apps.notifications.models import EmailDelivery
    from apps.notifications.services.email_service import deliver_email

    submission = submit_request_form(
        raw_token=None,
        submitted_name="Jane Prospect",
        submitted_email="jane@prospect.test",
        submitted_phone="0917-111-2222",
        answers=valid_answers(),
    )

    delivery = EmailDelivery.objects.get(template_key="client_request_requirements")
    assert delivery.recipient_email == "owner@example.com"
    labels = [item["label"] for item in delivery.context_json["answers"]]
    assert "Project Details" in labels
    assert "Project Requirements" in labels
    values = {item["label"]: item["value"] for item in delivery.context_json["answers"]}
    assert "company website" in values["Project Details"]
    assert "Responsive Design" in values["Project Requirements"]

    mail.outbox = []
    sent = deliver_email(delivery.id)
    assert sent.status == EmailDelivery.Status.SENT
    messages = [message for message in mail.outbox if message.to == ["owner@example.com"]]
    assert len(messages) == 1
    assert "Jane Prospect" in messages[0].subject
    assert "Project requirements:" in messages[0].body
    assert "company website" in messages[0].body
    assert submission.id.hex not in messages[0].body


@override_settings(PROJECT_REQUIREMENTS_EMAIL="")
def test_submission_skips_requirements_email_when_not_configured(admin_user):
    from apps.notifications.models import EmailDelivery

    submit_request_form(
        raw_token=None,
        submitted_name="Jane Prospect",
        submitted_email="jane@prospect.test",
        answers=valid_answers(),
    )

    assert not EmailDelivery.objects.filter(template_key="client_request_requirements").exists()


def test_email_deliveries_are_idempotent_per_event_and_recipient(admin_user):
    from apps.notifications.models import EmailDelivery
    from apps.notifications.services.notification_service import notify_team

    submission = submit_request_form(
        raw_token=None,
        submitted_name="Jane Prospect",
        submitted_email="jane@prospect.test",
        answers=valid_answers(),
    )
    first_count = EmailDelivery.objects.count()
    notify_team(
        event_type="client_request.submitted",
        title=f"New client request from {submission.submitted_name}",
        body="duplicate event",
        target_type="client_request_submission",
        target_id=str(submission.id),
        email_template_key="client_request_submitted",
        email_context={"submitted_name": submission.submitted_name},
    )
    assert EmailDelivery.objects.count() == first_count


def test_submission_validation_rejects_bad_answers(seeded_version):
    with pytest.raises(DomainError):
        submit_request_form(
            raw_token=None,
            submitted_name="Jane",
            submitted_email="jane@prospect.test",
            answers=valid_answers(project_type="website", project_details=""),
        )
    with pytest.raises(DomainError):
        submit_request_form(
            raw_token=None,
            submitted_name="Jane",
            submitted_email="jane@prospect.test",
            answers=valid_answers(project_type="not_a_choice"),
        )
    with pytest.raises(DomainError):
        submit_request_form(
            raw_token=None,
            submitted_name="Jane",
            submitted_email="jane@prospect.test",
            answers=valid_answers(features="responsive"),
        )
    with pytest.raises(DomainError):
        submit_request_form(
            raw_token=None,
            submitted_name="Jane",
            submitted_email="jane@prospect.test",
            answers=valid_answers(features=["responsive", "bogus"]),
        )
    with pytest.raises(DomainError):
        submit_request_form(
            raw_token=None,
            submitted_name="Jane",
            submitted_email="jane@prospect.test",
            answers={**valid_answers(), "unknown_key": "x"},
        )
    with pytest.raises(DomainError):
        submit_request_form(
            raw_token=None,
            submitted_name="Jane",
            submitted_email="jane@prospect.test",
            answers=valid_answers(timeline_start="2026-03-01", timeline_end="2026-01-01"),
        )
    assert Submission.objects.count() == 0


def test_submission_validates_yes_no_and_multiple_choice_types(admin_user):
    payload = custom_template_payload()
    template = create_template(
        actor=admin_user,
        data=payload,
        questions=payload["questions"],
    )
    version = template.versions.get(version_number=1)
    link, raw_token = create_form_link(actor=admin_user, template_version=version)

    with pytest.raises(DomainError):
        submit_request_form(
            raw_token=raw_token,
            submitted_name="Jane",
            submitted_email="jane@prospect.test",
            answers={"company": "Acme", "urgent": "yes"},
        )
    assert link.submissions.count() == 0

    submission = submit_request_form(
        raw_token=raw_token,
        submitted_name="Jane",
        submitted_email="jane@prospect.test",
        answers={"company": "Acme", "services": ["web", "app", "web"], "urgent": True, "notes": ""},
    )
    services = submission.answers.get(question_key="services")
    assert services.answer_json == ["web", "app"]
    assert not submission.answers.filter(question_key="notes").exists()


def test_link_submission_limit_and_unusable_links(admin_user, seeded_version):
    from apps.client_requests.services.link_service import resolve_usable_link

    link, raw_token = create_form_link(actor=admin_user, template_version=seeded_version)

    submit_request_form(
        raw_token=raw_token,
        submitted_name="Jane",
        submitted_email="jane@prospect.test",
        answers=valid_answers(),
    )
    link.refresh_from_db()
    assert link.submission_count == 1
    assert link.status == FormLink.Status.EXHAUSTED

    with pytest.raises(LinkUnavailableError):
        submit_request_form(
            raw_token=raw_token,
            submitted_name="Jane",
            submitted_email="jane@prospect.test",
            answers=valid_answers(),
        )
    assert Submission.objects.count() == 1

    expired_link, expired_token = create_form_link(
        actor=admin_user,
        template_version=seeded_version,
        expires_at=timezone.now() + timedelta(minutes=5),
    )
    FormLink.objects.filter(pk=expired_link.pk).update(
        expires_at=timezone.now() - timedelta(minutes=1)
    )
    with pytest.raises(LinkUnavailableError):
        submit_request_form(
            raw_token=expired_token,
            submitted_name="Jane",
            submitted_email="jane@prospect.test",
            answers=valid_answers(),
        )
    # The public lookup marks an expired link as expired.
    with pytest.raises(LinkUnavailableError):
        resolve_usable_link(expired_token)
    expired_link.refresh_from_db()
    assert expired_link.status == FormLink.Status.EXPIRED

    revoked_link, revoked_token = create_form_link(
        actor=admin_user, template_version=seeded_version
    )
    revoke_form_link(actor=admin_user, link_id=revoked_link.id)
    with pytest.raises(LinkUnavailableError):
        submit_request_form(
            raw_token=revoked_token,
            submitted_name="Jane",
            submitted_email="jane@prospect.test",
            answers=valid_answers(),
        )
    with pytest.raises(NotFoundError):
        submit_request_form(
            raw_token="not-a-real-token",
            submitted_name="Jane",
            submitted_email="jane@prospect.test",
            answers=valid_answers(),
        )


def test_link_for_client_links_submission_to_that_client(admin_user, client_record, seeded_version):
    _link, raw_token = create_form_link(
        actor=admin_user,
        client=client_record,
        template_version=seeded_version,
    )
    submission = submit_request_form(
        raw_token=raw_token,
        submitted_name="Jane Prospect",
        submitted_email="jane@prospect.test",
        answers=valid_answers(),
    )
    assert submission.client_id == client_record.id
    assert submission.form_link is not None


# --- Review, clarification, accept, decline -----------------------------------------


def _website_submission(**payload_overrides) -> Submission:
    payload = valid_submission_payload(**payload_overrides)
    return submit_request_form(
        raw_token=None,
        submitted_name=payload["submitted_name"],
        submitted_email=payload["submitted_email"],
        submitted_phone=payload["submitted_phone"],
        answers=payload["answers"],
    )


def test_review_flow_transitions(admin_user, member_user):
    submission = _website_submission()

    with pytest.raises(PermissionDeniedError):
        start_review(actor=member_user, submission_id=submission.id)
    started = start_review(actor=admin_user, submission_id=submission.id)
    assert started.status == Submission.Status.REVIEWING

    with pytest.raises(DomainError):
        request_clarification(actor=admin_user, submission_id=submission.id, review_notes="  ")
    clarified = request_clarification(
        actor=admin_user,
        submission_id=submission.id,
        review_notes="Which pages do you need?",
    )
    assert clarified.status == Submission.Status.NEEDS_CLARIFICATION
    assert "pages" in clarified.review_notes

    declined = decline_submission(
        actor=admin_user,
        submission_id=submission.id,
        review_notes="Out of scope for now.",
    )
    assert declined.status == Submission.Status.DECLINED
    with pytest.raises(ConflictError):
        accept_submission(actor=admin_user, submission_id=submission.id)
    with pytest.raises(ConflictError):
        decline_submission(actor=admin_user, submission_id=submission.id)


def test_accept_creates_client_with_duplicate_policy(admin_user):
    submission = _website_submission()
    accepted = accept_submission(actor=admin_user, submission_id=submission.id)

    assert accepted.status == Submission.Status.ACCEPTED
    client = accepted.client
    assert client is not None
    assert client.name == "Jane Prospect"
    assert client.primary_email == "jane@prospect.test"
    assert client.service_type == Client.ServiceType.WEBSITE
    assert Client.objects.filter(pk=client.id).exists()
    assert AuditEvent.objects.filter(action="client_request.accepted").exists()

    duplicate = _website_submission()
    with pytest.raises(ConflictError):
        accept_submission(actor=admin_user, submission_id=duplicate.id)
    duplicate.refresh_from_db()
    assert duplicate.status == Submission.Status.NEW
    with pytest.raises(ConflictError):
        accept_submission(
            actor=admin_user,
            submission_id=duplicate.id,
            confirm_duplicate=False,
        )
    # Confirm duplicate is allowed only when the submission is accepted again.
    accepted_duplicate = accept_submission(
        actor=admin_user,
        submission_id=duplicate.id,
        confirm_duplicate=True,
    )
    assert accepted_duplicate.status == Submission.Status.ACCEPTED


def test_accept_links_existing_client_without_creating_new_one(admin_user, client_record):
    submission = _website_submission()
    accepted = accept_submission(
        actor=admin_user,
        submission_id=submission.id,
        client_id=client_record.id,
    )
    assert accepted.client_id == client_record.id
    assert Client.objects.count() == 1


def test_accept_requires_admin_role(member_user):
    submission = _website_submission()
    with pytest.raises(PermissionDeniedError):
        accept_submission(actor=member_user, submission_id=submission.id)


def test_accept_with_unknown_client_fails(admin_user):
    submission = _website_submission()
    with pytest.raises(NotFoundError):
        accept_submission(
            actor=admin_user,
            submission_id=submission.id,
            client_id="00000000-0000-0000-0000-000000000000",
        )
    submission.refresh_from_db()
    assert submission.status == Submission.Status.NEW


def test_unseen_submission_count_and_mark_seen(api_client, admin_user, member_user):
    from apps.client_requests.services.submission_seen_service import (
        get_unseen_submission_count,
        mark_submissions_seen,
    )

    _website_submission()
    assert get_unseen_submission_count(user=member_user) == 1

    api_client.force_authenticate(user=member_user)
    unseen = api_client.get("/api/v1/client-requests/submissions/unseen/")
    assert unseen.status_code == 200
    assert unseen.json()["count"] == 1

    seen = api_client.post("/api/v1/client-requests/submissions/mark-seen/")
    assert seen.status_code == 200
    assert seen.json()["updated"] == 1
    assert api_client.get("/api/v1/client-requests/submissions/unseen/").json()["count"] == 0
    assert get_unseen_submission_count(user=member_user) == 0

    _website_submission()
    assert get_unseen_submission_count(user=member_user) == 1
    assert mark_submissions_seen(user=member_user) == 1
    assert get_unseen_submission_count(user=member_user) == 0

    # Seen state is per member: the admin has not opened the list yet.
    assert get_unseen_submission_count(user=admin_user) == 2


def test_answer_rows_snapshot_question_labels(admin_user):
    template = RequestTemplate.objects.create(
        name="Snapshot",
        is_active=True,
    )
    from apps.client_requests.services.template_service import _create_version_rows

    version = _create_version_rows(
        template=template,
        version_number=1,
        questions=[
            {
                "key": "company",
                "label": "Company name",
                "help_text": "",
                "question_type": "short_text",
                "is_required": True,
                "position": 1,
                "options_json": [],
                "validation_json": {},
            }
        ],
        actor=admin_user,
    )
    _link, raw_token = create_form_link(actor=admin_user, template_version=version)
    submission = submit_request_form(
        raw_token=raw_token,
        submitted_name="Jane",
        submitted_email="jane@prospect.test",
        answers={"company": "Acme"},
    )
    answer = Answer.objects.get(submission=submission)
    assert answer.question_key == "company"
    assert answer.question_label == "Company name"
