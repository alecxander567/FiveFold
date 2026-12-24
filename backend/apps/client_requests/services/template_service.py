"""Request template and immutable version services."""

from typing import Any

from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.services import record_audit_event
from apps.client_requests.models import Question, RequestTemplate, TemplateVersion
from apps.client_requests.selectors.form_selectors import get_latest_version
from common.exceptions import DomainError, NotFoundError, PermissionDeniedError

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)
TEMPLATE_WRITABLE_FIELDS = {"name", "description", "is_active", "is_default"}


def _assert_team_admin(actor: User) -> None:
    if actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(
            "Only an Administrator or Co-Administrator can manage request templates."
        )


def _clean_template_data(data: dict[str, Any]) -> dict[str, Any]:
    cleaned = {key: value for key, value in data.items() if key in TEMPLATE_WRITABLE_FIELDS}
    if "name" in cleaned:
        name = (cleaned["name"] or "").strip()
        if not name:
            raise DomainError("Template name is required.")
        cleaned["name"] = name
    return cleaned


def _clean_questions(questions: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if not questions:
        raise DomainError("A template version needs at least one question.")
    cleaned: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    seen_positions: set[int] = set()
    for index, question in enumerate(questions):
        key = str(question.get("key", "")).strip()
        label = str(question.get("label", "")).strip()
        question_type = str(question.get("question_type", "")).strip()
        if not key or not label:
            raise DomainError("Every question needs a key and a label.")
        if key in seen_keys:
            raise DomainError(f"Duplicate question key: {key}.")
        if question_type not in Question.QuestionType.values:
            raise DomainError(f"Unsupported question type: {question_type}.")
        position = question.get("position") or index + 1
        try:
            position = int(position)
        except (TypeError, ValueError) as exc:
            raise DomainError("Question position must be a positive integer.") from exc
        if position < 1:
            raise DomainError("Question position must be a positive integer.")
        if position in seen_positions:
            raise DomainError(f"Duplicate question position: {position}.")
        seen_keys.add(key)
        seen_positions.add(position)
        cleaned.append(
            {
                "key": key,
                "label": label,
                "help_text": str(question.get("help_text") or ""),
                "question_type": question_type,
                "is_required": bool(question.get("is_required", False)),
                "position": position,
                "options_json": question.get("options_json", question.get("options")) or [],
                "validation_json": (
                    question.get("validation_json", question.get("validation")) or {}
                ),
            }
        )
    return cleaned


def _create_version_rows(
    *,
    template: RequestTemplate,
    version_number: int,
    questions: list[dict[str, Any]],
    actor: User | None,
) -> TemplateVersion:
    version = TemplateVersion.objects.create(
        template=template,
        version_number=version_number,
        created_by=actor,
        published_at=timezone.now(),
    )
    Question.objects.bulk_create(
        [Question(template_version=version, **question) for question in questions]
    )
    return version


def create_template(
    *,
    actor: User,
    data: dict[str, Any],
    questions: list[dict[str, Any]] | None = None,
    request: HttpRequest | None = None,
) -> RequestTemplate:
    _assert_team_admin(actor)
    cleaned = _clean_template_data(data)
    cleaned_questions = _clean_questions(questions) if questions is not None else None
    with transaction.atomic():
        if cleaned.get("is_default"):
            RequestTemplate.objects.filter(is_default=True).update(is_default=False)
        template = RequestTemplate.objects.create(created_by=actor, **cleaned)
        if cleaned_questions:
            _create_version_rows(
                template=template,
                version_number=1,
                questions=cleaned_questions,
                actor=actor,
            )
        record_audit_event(
            action="client_request.template_created",
            target_type="request_template",
            target_id=template.id,
            actor=actor,
            after={
                "name": template.name,
                "is_active": template.is_active,
                "is_default": template.is_default,
                "has_initial_version": bool(cleaned_questions),
            },
            request=request,
        )
    return template


def update_template(
    *,
    actor: User,
    template_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> RequestTemplate:
    _assert_team_admin(actor)
    template = RequestTemplate.objects.filter(pk=template_id).first()
    if template is None:
        raise NotFoundError("Request template not found.")
    cleaned = _clean_template_data(data)
    changed = {
        field: value for field, value in cleaned.items() if getattr(template, field) != value
    }
    if not changed:
        return template
    with transaction.atomic():
        if changed.get("is_default"):
            RequestTemplate.objects.filter(is_default=True).exclude(pk=template.pk).update(
                is_default=False
            )
        for field, value in changed.items():
            setattr(template, field, value)
        template.save(update_fields=[*changed.keys(), "updated_at"])
        record_audit_event(
            action="client_request.template_updated",
            target_type="request_template",
            target_id=template.id,
            actor=actor,
            after={"changed_fields": sorted(changed.keys())},
            request=request,
        )
    return template


def create_template_version(
    *,
    actor: User,
    template_id: object,
    questions: list[dict[str, Any]] | None = None,
    request: HttpRequest | None = None,
) -> TemplateVersion:
    """Create the next immutable version. Existing versions are never changed."""
    _assert_team_admin(actor)
    template = RequestTemplate.objects.filter(pk=template_id).first()
    if template is None:
        raise NotFoundError("Request template not found.")

    with transaction.atomic():
        latest = get_latest_version(template.id)
        if questions is None:
            if latest is None:
                raise DomainError("A template version needs at least one question.")
            questions = [
                {
                    "key": question.key,
                    "label": question.label,
                    "help_text": question.help_text,
                    "question_type": question.question_type,
                    "is_required": question.is_required,
                    "position": question.position,
                    "options_json": question.options_json,
                    "validation_json": question.validation_json,
                }
                for question in latest.questions.all()
            ]
        cleaned_questions = _clean_questions(questions)
        next_number = (latest.version_number + 1) if latest else 1
        version = _create_version_rows(
            template=template,
            version_number=next_number,
            questions=cleaned_questions,
            actor=actor,
        )
        record_audit_event(
            action="client_request.template_version_created",
            target_type="template_version",
            target_id=version.id,
            actor=actor,
            after={
                "template_id": str(template.id),
                "version_number": version.version_number,
                "question_count": len(cleaned_questions),
            },
            request=request,
        )
    return version
