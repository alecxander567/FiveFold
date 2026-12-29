"""Submission intake, answer validation, and review services."""

from datetime import date
from typing import Any

from django.conf import settings
from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.services import record_audit_event
from apps.client_requests.models import Answer, Question, Submission, TemplateVersion
from apps.client_requests.selectors.form_selectors import get_default_template_version
from apps.client_requests.services.link_service import (
    consume_link_submission,
    get_link_by_token,
)
from apps.clients.models import Client
from apps.clients.services.activity_service import record_client_activity
from apps.clients.services.client_service import create_client
from apps.notifications.services.notification_service import notify_team, queue_event_email
from common.exceptions import ConflictError, DomainError, NotFoundError, PermissionDeniedError

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)
MAX_TEXT_LENGTH = 5000
DEFAULT_MAX_TEXT_LENGTH = 5000
PROJECT_TYPE_TO_SERVICE_TYPE = {
    "website": Client.ServiceType.WEBSITE,
    "mobile_app": Client.ServiceType.MOBILE_APP,
    "ui_ux": Client.ServiceType.UI_UX,
    "software": Client.ServiceType.SOFTWARE,
    "other": Client.ServiceType.OTHER,
}
DATE_FORMAT_HINT = "YYYY-MM-DD"
REVIEWABLE_STATUSES = (
    Submission.Status.NEW,
    Submission.Status.REVIEWING,
    Submission.Status.NEEDS_CLARIFICATION,
)


def _assert_team_admin(actor: User) -> None:
    if actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(
            "Only an Administrator or Co-Administrator can review client requests."
        )


def _empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, list):
        return len(value) == 0
    return False


def _choice_values(question: Question) -> list[str]:
    values: list[str] = []
    for option in question.options_json or []:
        if isinstance(option, dict) and option.get("value") is not None:
            values.append(str(option["value"]))
    return values


def _clean_text_answer(question: Question, value: Any) -> str:
    if not isinstance(value, str):
        raise DomainError(f"Question '{question.label}' expects a text answer.")
    text = value.strip()
    max_length = (question.validation_json or {}).get("max_length", DEFAULT_MAX_TEXT_LENGTH)
    if not isinstance(max_length, int) or max_length < 1:
        max_length = DEFAULT_MAX_TEXT_LENGTH
    max_length = min(max_length, MAX_TEXT_LENGTH)
    if len(text) > max_length:
        raise DomainError(
            f"Answer for '{question.label}' must be {max_length} characters or fewer."
        )
    return text


def _clean_answer(question: Question, value: Any) -> Any:
    question_type = question.question_type
    if question_type in Question.TEXT_TYPES:
        text = _clean_text_answer(question, value)
        if (question.validation_json or {}).get("format") == "date":
            try:
                date.fromisoformat(text)
            except ValueError as exc:
                raise DomainError(
                    f"Question '{question.label}' expects a date in {DATE_FORMAT_HINT} format."
                ) from exc
        return text

    if question_type == Question.QuestionType.SINGLE_CHOICE:
        if not isinstance(value, str):
            raise DomainError(f"Question '{question.label}' expects one choice value.")
        if value not in _choice_values(question):
            raise DomainError(f"Invalid choice for '{question.label}'.")
        return value

    if question_type == Question.QuestionType.MULTIPLE_CHOICE:
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            raise DomainError(f"Question '{question.label}' expects a list of choice values.")
        unique_values: list[str] = []
        for item in value:
            if item not in unique_values:
                unique_values.append(item)
        allowed = _choice_values(question)
        invalid = [item for item in unique_values if item not in allowed]
        if invalid:
            raise DomainError(f"Invalid choice for '{question.label}'.")
        return unique_values

    if question_type == Question.QuestionType.YES_NO:
        if not isinstance(value, bool):
            raise DomainError(f"Question '{question.label}' expects true or false.")
        return value

    raise DomainError(f"Unsupported question type for '{question.label}'.")


def validate_answers(version: TemplateVersion, raw_answers: Any) -> dict[str, Any]:
    """Validate raw answers against the template version definition."""
    if raw_answers is None:
        raw_answers = {}
    if not isinstance(raw_answers, dict):
        raise DomainError("Answers must be a JSON object keyed by question key.")

    questions = list(version.questions.all())
    by_key = {question.key: question for question in questions}
    unknown = [key for key in raw_answers if key not in by_key]
    if unknown:
        raise DomainError(f"Unknown question(s): {', '.join(sorted(map(str, unknown)))}.")

    cleaned: dict[str, Any] = {}
    for question in questions:
        value = raw_answers.get(question.key)
        if _empty(value):
            if question.is_required:
                raise DomainError(f"Question '{question.label}' is required.")
            continue
        cleaned[question.key] = _clean_answer(question, value)

    start = cleaned.get("timeline_start")
    end = cleaned.get("timeline_end")
    if isinstance(start, str) and isinstance(end, str):
        try:
            if date.fromisoformat(end) < date.fromisoformat(start):
                raise DomainError("The end date must not be before the start date.")
        except ValueError:
            pass
    return cleaned


def _create_answers(
    *,
    submission: Submission,
    version: TemplateVersion,
    cleaned: dict[str, Any],
) -> None:
    questions = {question.key: question for question in version.questions.all()}
    Answer.objects.bulk_create(
        [
            Answer(
                submission=submission,
                question=questions.get(key),
                question_key=key,
                question_label=questions[key].label if key in questions else key,
                answer_json=value,
            )
            for key, value in cleaned.items()
        ]
    )


def _option_label(question: Question | None, value: str) -> str:
    if question is None:
        return value
    for option in question.options_json or []:
        if isinstance(option, dict) and str(option.get("value")) == value:
            return str(option.get("label") or value)
    return value


def _answer_email_value(answer: Answer) -> str:
    value = answer.answer_json
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, list):
        return ", ".join(_option_label(answer.question, str(item)) for item in value)
    if (
        answer.question is not None
        and answer.question.question_type == Question.QuestionType.SINGLE_CHOICE
    ):
        return _option_label(answer.question, str(value))
    return "" if value is None else str(value)


def _submission_email_context(submission: Submission, version: TemplateVersion) -> dict[str, Any]:
    answers = [
        {"label": answer.question_label, "value": _answer_email_value(answer)}
        for answer in submission.answers.select_related("question").order_by(
            "question__position", "created_at"
        )
    ]
    return {
        "submitted_name": submission.submitted_name,
        "submitted_email": submission.submitted_email,
        "submitted_phone": submission.submitted_phone,
        "template_name": version.template.name,
        "answers": answers,
    }


def _notify_team_of_submission(submission: Submission, version: TemplateVersion) -> None:
    template_name = version.template.name
    context = _submission_email_context(submission, version)
    notify_team(
        event_type="client_request.submitted",
        title=f"New client request from {submission.submitted_name}",
        body=f"{submission.submitted_name} submitted {template_name}.",
        target_type="client_request_submission",
        target_id=str(submission.id),
        email_template_key="client_request_submitted",
        email_context=context,
    )
    requirements_email = (getattr(settings, "PROJECT_REQUIREMENTS_EMAIL", "") or "").strip()
    if requirements_email:
        queue_event_email(
            event_key=f"client_request_requirements:{submission.id}:{requirements_email.lower()}",
            recipient_email=requirements_email,
            template_key="client_request_requirements",
            context=context,
        )


def submit_request_form(
    *,
    raw_token: str | None,
    submitted_name: str,
    submitted_email: str,
    submitted_phone: str = "",
    answers: Any = None,
    request: HttpRequest | None = None,
) -> Submission:
    """Validate and store one public submission.

    ``raw_token`` None means the permanent public website form (default active
    template). A token means a generated client/prospect link.
    """
    name = (submitted_name or "").strip()
    if not name:
        raise DomainError("Your name is required.")
    email = (submitted_email or "").strip().lower()
    if not email:
        raise DomainError("Your email address is required.")
    phone = (submitted_phone or "").strip()

    with transaction.atomic():
        if raw_token is not None:
            link = get_link_by_token(raw_token, for_update=True)
            version = link.template_version
        else:
            link = None
            version = get_default_template_version()
            if version is None or not version.template.is_active:
                raise NotFoundError("No active request form is configured.")

        cleaned = validate_answers(version, answers)

        if link is not None:
            # Re-validates expiry, revocation, and limit under a row lock.
            consume_link_submission(link)

        submission = Submission.objects.create(
            form_link=link,
            template_version=version,
            client=link.client if link is not None else None,
            submitted_name=name[:200],
            submitted_email=email[:254],
            submitted_phone=phone[:30],
            status=Submission.Status.NEW,
            submitted_at=timezone.now(),
        )
        _create_answers(submission=submission, version=version, cleaned=cleaned)
        record_audit_event(
            action="client_request.submission_received",
            target_type="client_request_submission",
            target_id=submission.id,
            after={
                "template_id": str(version.template_id),
                "version_number": version.version_number,
                "source": "form_link" if link is not None else "website",
                "client_id": str(link.client_id) if link is not None and link.client_id else None,
            },
            request=request,
        )
        _notify_team_of_submission(submission, version)
    return submission


def _get_submission_for_update(submission_id: object) -> Submission:
    submission = (
        Submission.objects.select_for_update(of=("self",))
        .select_related("client", "template_version__template", "form_link")
        .filter(pk=submission_id)
        .first()
    )
    if submission is None:
        raise NotFoundError("Submission not found.")
    return submission


def start_review(
    *,
    actor: User,
    submission_id: object,
    request: HttpRequest | None = None,
) -> Submission:
    _assert_team_admin(actor)
    with transaction.atomic():
        submission = _get_submission_for_update(submission_id)
        if submission.status == Submission.Status.REVIEWING:
            return submission
        if submission.status not in (Submission.Status.NEW, Submission.Status.NEEDS_CLARIFICATION):
            raise ConflictError(f"Cannot start review from status '{submission.status}'.")
        previous = submission.status
        submission.status = Submission.Status.REVIEWING
        submission.reviewed_by = actor
        submission.reviewed_at = timezone.now()
        submission.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
        record_audit_event(
            action="client_request.review_started",
            target_type="client_request_submission",
            target_id=submission.id,
            actor=actor,
            before={"status": previous},
            after={"status": submission.status},
            request=request,
        )
    return submission


def request_clarification(
    *,
    actor: User,
    submission_id: object,
    review_notes: str,
    request: HttpRequest | None = None,
) -> Submission:
    _assert_team_admin(actor)
    notes = (review_notes or "").strip()
    if not notes:
        raise DomainError("Clarification notes are required.")
    with transaction.atomic():
        submission = _get_submission_for_update(submission_id)
        if submission.status not in (Submission.Status.NEW, Submission.Status.REVIEWING):
            raise ConflictError(f"Cannot request clarification from status '{submission.status}'.")
        previous = submission.status
        submission.status = Submission.Status.NEEDS_CLARIFICATION
        submission.reviewed_by = actor
        submission.reviewed_at = timezone.now()
        submission.review_notes = notes
        submission.save(
            update_fields=["status", "reviewed_by", "reviewed_at", "review_notes", "updated_at"]
        )
        record_audit_event(
            action="client_request.clarification_requested",
            target_type="client_request_submission",
            target_id=submission.id,
            actor=actor,
            before={"status": previous},
            after={"status": submission.status},
            request=request,
        )
    return submission


def decline_submission(
    *,
    actor: User,
    submission_id: object,
    review_notes: str = "",
    request: HttpRequest | None = None,
) -> Submission:
    _assert_team_admin(actor)
    with transaction.atomic():
        submission = _get_submission_for_update(submission_id)
        if submission.status not in REVIEWABLE_STATUSES:
            raise ConflictError(f"Cannot decline a submission with status '{submission.status}'.")
        previous = submission.status
        submission.status = Submission.Status.DECLINED
        submission.reviewed_by = actor
        submission.reviewed_at = timezone.now()
        submission.review_notes = (review_notes or "").strip()
        submission.save(
            update_fields=["status", "reviewed_by", "reviewed_at", "review_notes", "updated_at"]
        )
        record_audit_event(
            action="client_request.declined",
            target_type="client_request_submission",
            target_id=submission.id,
            actor=actor,
            before={"status": previous},
            after={"status": submission.status},
            request=request,
        )
    return submission


def _answer_value(submission: Submission, key: str) -> Any:
    answer = submission.answers.filter(question_key=key).first()
    return answer.answer_json if answer is not None else None


def accept_submission(
    *,
    actor: User,
    submission_id: object,
    client_id: object | None = None,
    confirm_duplicate: bool = False,
    review_notes: str | None = None,
    request: HttpRequest | None = None,
) -> Submission:
    """Accept a submission and link it to a client.

    When the submission has no linked client yet, either link the supplied
    existing client or create a new client from the submitted contact details.
    Client creation applies the standard duplicate policy.
    """
    _assert_team_admin(actor)
    with transaction.atomic():
        submission = _get_submission_for_update(submission_id)
        if submission.status == Submission.Status.ACCEPTED:
            return submission
        if submission.status == Submission.Status.CONVERTED:
            raise ConflictError("This submission was already converted to a project.")
        if submission.status == Submission.Status.DECLINED:
            raise ConflictError("A declined submission cannot be accepted.")
        if submission.status not in REVIEWABLE_STATUSES:
            raise ConflictError(f"Cannot accept a submission with status '{submission.status}'.")

        client = submission.client
        if client is None:
            if client_id is not None:
                client = Client.objects.filter(pk=client_id).first()
                if client is None:
                    raise NotFoundError("Client not found.")
            else:
                project_type = _answer_value(submission, "project_type")
                service_type = PROJECT_TYPE_TO_SERVICE_TYPE.get(
                    project_type if isinstance(project_type, str) else "",
                    Client.ServiceType.OTHER,
                )
                client = create_client(
                    actor=actor,
                    data={
                        "client_type": Client.ClientType.INDIVIDUAL,
                        "name": submission.submitted_name,
                        "primary_email": submission.submitted_email,
                        "primary_phone": submission.submitted_phone,
                        "service_type": service_type,
                    },
                    confirm_duplicate=confirm_duplicate,
                    request=request,
                )
                record_client_activity(
                    client=client,
                    actor=actor,
                    action="client.request_accepted",
                    summary="Client created from a client request.",
                    metadata={"submission_id": str(submission.id)},
                    request=request,
                )

        previous = submission.status
        submission.client = client
        submission.status = Submission.Status.ACCEPTED
        submission.reviewed_by = actor
        submission.reviewed_at = timezone.now()
        fields = ["client", "status", "reviewed_by", "reviewed_at", "updated_at"]
        if review_notes is not None:
            submission.review_notes = review_notes.strip()
            fields.append("review_notes")
        submission.save(update_fields=fields)
        record_audit_event(
            action="client_request.accepted",
            target_type="client_request_submission",
            target_id=submission.id,
            actor=actor,
            before={"status": previous},
            after={"status": submission.status, "client_id": str(client.id)},
            request=request,
        )
    return submission
