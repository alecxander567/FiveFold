"""Query composition for request templates, form links, and submissions."""

from django.db.models import Prefetch, Q, QuerySet

from apps.client_requests.models import (
    Answer,
    FormLink,
    RequestTemplate,
    Submission,
    TemplateVersion,
)


def get_templates_queryset(
    *,
    search: str | None = None,
    is_active: str | None = None,
) -> QuerySet[RequestTemplate]:
    queryset = (
        RequestTemplate.objects.select_related("created_by")
        .prefetch_related("versions__questions")
        .all()
    )
    if search:
        queryset = queryset.filter(Q(name__icontains=search) | Q(description__icontains=search))
    if is_active in {"true", "false"}:
        queryset = queryset.filter(is_active=is_active == "true")
    return queryset.order_by("-is_default", "-created_at")


def get_template_detail_queryset() -> QuerySet[RequestTemplate]:
    return RequestTemplate.objects.select_related("created_by").prefetch_related(
        "versions__questions",
        "versions__created_by",
    )


def get_latest_version(template_id: object) -> TemplateVersion | None:
    return (
        TemplateVersion.objects.select_related("template", "created_by")
        .prefetch_related("questions")
        .filter(template_id=template_id)
        .order_by("-version_number")
        .first()
    )


def get_default_template_version() -> TemplateVersion | None:
    template = (
        RequestTemplate.objects.filter(is_active=True, is_default=True)
        .order_by("-created_at")
        .first()
    )
    if template is None:
        return None
    return get_latest_version(template.id)


def get_links_queryset(
    *,
    status: str | None = None,
    client_id: object | None = None,
    search: str | None = None,
) -> QuerySet[FormLink]:
    queryset = FormLink.objects.select_related(
        "client",
        "template_version__template",
        "created_by",
    )
    if status:
        queryset = queryset.filter(status=status)
    if client_id:
        queryset = queryset.filter(client_id=client_id)
    if search:
        queryset = queryset.filter(
            Q(client__name__icontains=search)
            | Q(client__organization_name__icontains=search)
            | Q(template_version__template__name__icontains=search)
        )
    return queryset.order_by("-created_at")


def get_submissions_queryset(
    *,
    status: str | None = None,
    client_id: object | None = None,
    template_id: object | None = None,
    source: str | None = None,
    search: str | None = None,
    ordering: str | None = None,
) -> QuerySet[Submission]:
    queryset = Submission.objects.select_related(
        "form_link__client",
        "template_version__template",
        "client",
        "reviewed_by",
        "converted_project",
    )
    if status:
        queryset = queryset.filter(status=status)
    if client_id:
        queryset = queryset.filter(client_id=client_id)
    if template_id:
        queryset = queryset.filter(template_version__template_id=template_id)
    if source == "website":
        queryset = queryset.filter(form_link__isnull=True)
    elif source == "form_link":
        queryset = queryset.filter(form_link__isnull=False)
    if search:
        queryset = queryset.filter(
            Q(submitted_name__icontains=search)
            | Q(submitted_email__icontains=search)
            | Q(submitted_phone__icontains=search)
        )
    allowed_ordering = {
        "submitted_at",
        "-submitted_at",
        "status",
        "-status",
        "reviewed_at",
        "-reviewed_at",
    }
    field = ordering if ordering in allowed_ordering else "-submitted_at"
    return queryset.order_by(field)


def get_submission_detail_queryset() -> QuerySet[Submission]:
    ordered_answers = Answer.objects.select_related("question").order_by(
        "question__position", "created_at"
    )
    return Submission.objects.select_related(
        "form_link__client",
        "template_version__template",
        "client",
        "reviewed_by",
        "converted_project",
    ).prefetch_related(Prefetch("answers", queryset=ordered_answers, to_attr="ordered_answers"))


def get_submission_answers_queryset(*, submission_id: object) -> QuerySet[Answer]:
    return (
        Answer.objects.select_related("question")
        .filter(submission_id=submission_id)
        .order_by("question__position", "created_at")
    )
