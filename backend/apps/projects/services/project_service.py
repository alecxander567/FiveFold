"""Project management services, including request conversion."""

from datetime import date
from typing import Any

from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import MemberProfile, User
from apps.audit.services import record_audit_event
from apps.client_requests.models import Submission
from apps.clients.services.activity_service import record_client_activity
from apps.notifications.services.notification_service import notify_user
from apps.projects.models import Milestone, Project, ProjectMember
from apps.projects.selectors.project_selectors import get_project_detail_queryset
from apps.projects.services.activity_service import record_project_activity
from common.exceptions import (
    ConflictError,
    DomainError,
    NotFoundError,
    PermissionDeniedError,
)

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)
PROJECT_WRITABLE_FIELDS = {
    "name",
    "summary",
    "description",
    "priority",
    "start_date",
    "target_end_date",
    "project_lead",
}
MILESTONE_WRITABLE_FIELDS = {"title", "description", "due_date", "status", "position"}
ADMIN_ONLY_TARGET_STATUSES = (
    Project.Status.COMPLETED,
    Project.Status.CANCELLED,
    Project.Status.ARCHIVED,
)
STATUS_TRANSITIONS: dict[str, set[str]] = {
    Project.Status.DRAFT: {Project.Status.PLANNING, Project.Status.CANCELLED},
    Project.Status.PLANNING: {
        Project.Status.IN_PROGRESS,
        Project.Status.ON_HOLD,
        Project.Status.CANCELLED,
    },
    Project.Status.IN_PROGRESS: {
        Project.Status.ON_HOLD,
        Project.Status.REVIEW,
        Project.Status.CANCELLED,
    },
    Project.Status.ON_HOLD: {Project.Status.IN_PROGRESS, Project.Status.CANCELLED},
    Project.Status.REVIEW: {
        Project.Status.IN_PROGRESS,
        Project.Status.COMPLETED,
        Project.Status.CANCELLED,
    },
    Project.Status.COMPLETED: {Project.Status.ARCHIVED},
    Project.Status.CANCELLED: {Project.Status.ARCHIVED},
    Project.Status.ARCHIVED: set(),
}


def _assert_team_admin(actor: User, message: str) -> None:
    if actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(message)


def user_is_approved_member(user: User) -> bool:
    if not user or not user.is_active:
        return False
    if user.role == User.Role.ADMIN:
        return True
    profile = getattr(user, "profile", None)
    return profile is not None and profile.approval_status == MemberProfile.ApprovalStatus.APPROVED


def _assert_assignable_user(user: User | None, label: str = "User") -> None:
    if user is None:
        return
    if not user_is_approved_member(user):
        raise DomainError(f"{label} must be an active approved team member.")


def can_manage_project(actor: User, project: Project) -> bool:
    if actor.role in TEAM_ADMIN_ROLES:
        return True
    return project.project_lead_id is not None and project.project_lead_id == actor.id


def assert_can_manage_project(actor: User, project: Project) -> None:
    if not can_manage_project(actor, project):
        raise PermissionDeniedError(
            "Only an Administrator, Co-Administrator, or the project lead can manage this project."
        )


def assert_can_view_project(actor: User, project: Project) -> None:
    if actor.role in TEAM_ADMIN_ROLES or project.project_lead_id == actor.id:
        return
    if ProjectMember.objects.filter(
        project=project,
        user=actor,
        left_at__isnull=True,
    ).exists():
        return
    raise PermissionDeniedError("You do not have access to this project.")


def get_project(project_id: object) -> Project:
    project = get_project_detail_queryset().filter(pk=project_id).first()
    if project is None:
        raise NotFoundError("Project not found.")
    return project


def _validate_date_range(start_date, target_end_date) -> None:
    if start_date and target_end_date and target_end_date < start_date:
        raise DomainError("The target end date must not be before the start date.")


def _validate_status_value(status_value: str) -> None:
    if status_value not in Project.Status.values:
        raise DomainError("Invalid project status.")


def create_project(
    *,
    actor: User,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> Project:
    _assert_team_admin(
        actor,
        "Only an Administrator or Co-Administrator can create projects.",
    )
    payload = {key: value for key, value in data.items() if key in PROJECT_WRITABLE_FIELDS}
    payload["client"] = data.get("client")
    payload["source_submission"] = data.get("source_submission")
    if payload.get("client") is None:
        raise DomainError("A client is required.")
    name = (payload.get("name") or "").strip()
    if not name:
        raise DomainError("Project name is required.")
    payload["name"] = name[:200]
    status_value = data.get("status") or Project.Status.DRAFT
    _validate_status_value(status_value)
    if status_value not in (Project.Status.DRAFT, Project.Status.PLANNING):
        raise DomainError("New projects must start in Draft or Planning status.")
    priority_value = payload.get("priority") or Project.Priority.MEDIUM
    if priority_value not in Project.Priority.values:
        raise DomainError("Invalid project priority.")
    payload["priority"] = priority_value
    _validate_date_range(payload.get("start_date"), payload.get("target_end_date"))
    project_lead = payload.get("project_lead") or actor
    payload["project_lead"] = project_lead
    _assert_assignable_user(project_lead, "Project lead")

    with transaction.atomic():
        project = Project.objects.create(
            client=payload.pop("client"),
            source_submission=payload.pop("source_submission"),
            status=status_value,
            created_by=actor,
            **payload,
        )
        if project.project_lead_id:
            ProjectMember.objects.get_or_create(
                project=project,
                user=project.project_lead,
                defaults={"project_role": "lead"},
            )
        record_project_activity(
            project=project,
            actor=actor,
            action="project.created",
            summary=f"Project {project.name} created.",
            metadata={"status": project.status, "client_id": str(project.client_id)},
            request=request,
        )
    return get_project(project.id)


def update_project(
    *,
    actor: User,
    project_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> Project:
    project = get_project(project_id)
    assert_can_manage_project(actor, project)
    cleaned = {key: value for key, value in data.items() if key in PROJECT_WRITABLE_FIELDS}
    if "name" in cleaned:
        name = (cleaned["name"] or "").strip()
        if not name:
            raise DomainError("Project name is required.")
        cleaned["name"] = name[:200]
    if "priority" in cleaned and cleaned["priority"] not in Project.Priority.values:
        raise DomainError("Invalid project priority.")
    if "project_lead" in cleaned:
        _assert_assignable_user(cleaned["project_lead"], "Project lead")
    _validate_date_range(
        cleaned.get("start_date", project.start_date),
        cleaned.get("target_end_date", project.target_end_date),
    )
    changed = {field: value for field, value in cleaned.items() if getattr(project, field) != value}
    if not changed:
        return get_project(project.id)

    with transaction.atomic():
        for field, value in changed.items():
            setattr(project, field, value)
        project.save(update_fields=[*changed.keys(), "updated_at"])
        if "project_lead" in changed and project.project_lead_id:
            ProjectMember.objects.get_or_create(
                project=project,
                user=project.project_lead,
                defaults={"project_role": "lead"},
            )
        record_project_activity(
            project=project,
            actor=actor,
            action="project.updated",
            summary="Project details updated.",
            metadata={"changed_fields": sorted(changed.keys())},
            request=request,
        )
    return get_project(project.id)


def transition_project_status(
    *,
    actor: User,
    project_id: object,
    new_status: str,
    request: HttpRequest | None = None,
) -> Project:
    project = get_project(project_id)
    assert_can_manage_project(actor, project)
    _validate_status_value(new_status)
    if new_status == project.status:
        return project
    if new_status in ADMIN_ONLY_TARGET_STATUSES and actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(
            "Only an Administrator or Co-Administrator can complete, cancel, or archive a project."
        )
    allowed = STATUS_TRANSITIONS.get(project.status, set())
    if new_status not in allowed:
        raise DomainError(
            f"Cannot change project status from '{project.status}' to '{new_status}'."
        )
    with transaction.atomic():
        previous = project.status
        project.status = new_status
        fields = ["status", "updated_at"]
        if new_status == Project.Status.IN_PROGRESS and project.actual_start_at is None:
            project.actual_start_at = timezone.now()
            fields.append("actual_start_at")
        if new_status == Project.Status.COMPLETED:
            project.completed_at = timezone.now()
            fields.append("completed_at")
        project.save(update_fields=fields)
        record_project_activity(
            project=project,
            actor=actor,
            action="project.status_changed",
            summary=f"Status changed from {previous} to {new_status}.",
            metadata={"before": previous, "after": new_status},
            request=request,
        )
    return get_project(project.id)


def archive_project(
    *,
    actor: User,
    project_id: object,
    request: HttpRequest | None = None,
) -> Project:
    _assert_team_admin(
        actor,
        "Only an Administrator or Co-Administrator can archive projects.",
    )
    project = get_project(project_id)
    if project.status == Project.Status.ARCHIVED:
        return project
    with transaction.atomic():
        previous = project.status
        project.status = Project.Status.ARCHIVED
        project.save(update_fields=["status", "updated_at"])
        record_project_activity(
            project=project,
            actor=actor,
            action="project.archived",
            summary=f"Project archived (was {previous}).",
            metadata={"before": previous, "after": project.status},
            request=request,
        )
    return get_project(project.id)


def restore_project(
    *,
    actor: User,
    project_id: object,
    request: HttpRequest | None = None,
) -> Project:
    _assert_team_admin(
        actor,
        "Only an Administrator or Co-Administrator can restore projects.",
    )
    project = get_project(project_id)
    if project.status != Project.Status.ARCHIVED:
        raise DomainError("Only archived projects can be restored.")
    with transaction.atomic():
        project.status = Project.Status.DRAFT
        project.save(update_fields=["status", "updated_at"])
        record_project_activity(
            project=project,
            actor=actor,
            action="project.restored",
            summary="Project restored to Draft.",
            metadata={"before": Project.Status.ARCHIVED, "after": project.status},
            request=request,
        )
    return get_project(project.id)


def add_project_member(
    *,
    actor: User,
    project_id: object,
    user: User,
    project_role: str = "member",
    request: HttpRequest | None = None,
) -> ProjectMember:
    project = get_project(project_id)
    assert_can_manage_project(actor, project)
    _assert_assignable_user(user)
    role = (project_role or "member").strip()[:50] or "member"
    with transaction.atomic():
        membership = ProjectMember.objects.filter(project=project, user=user).first()
        if membership is None:
            membership = ProjectMember.objects.create(
                project=project,
                user=user,
                project_role=role,
            )
            action = "project.member_added"
        elif membership.left_at is not None:
            membership.left_at = None
            membership.joined_at = timezone.now()
            membership.project_role = role
            membership.save(update_fields=["left_at", "joined_at", "project_role"])
            action = "project.member_added"
        elif membership.project_role != role:
            membership.project_role = role
            membership.save(update_fields=["project_role"])
            action = "project.member_updated"
        else:
            return membership
        record_project_activity(
            project=project,
            actor=actor,
            action=action,
            summary=f"{user.email} added as {role}."
            if action == "project.member_added"
            else (f"{user.email} role changed to {role}."),
            metadata={"user_id": str(user.id), "project_role": role},
            request=request,
        )
        notify_user(
            recipient=user,
            event_type="project.member_added",
            title=f"You were added to {project.name}",
            body=f"You were added to the project {project.name} as {role}.",
            target_type="project",
            target_id=str(project.id),
            email_template_key="project_member_added",
            email_context={
                "project_name": project.name,
                "project_role": role,
            },
        )
    return membership


def remove_project_member(
    *,
    actor: User,
    project_id: object,
    user_id: object,
    request: HttpRequest | None = None,
) -> ProjectMember:
    project = get_project(project_id)
    assert_can_manage_project(actor, project)
    membership = ProjectMember.objects.filter(
        project=project,
        user_id=user_id,
        left_at__isnull=True,
    ).first()
    if membership is None:
        raise NotFoundError("Project member not found.")
    if project.project_lead_id == membership.user_id:
        raise DomainError("Reassign the project lead before removing them from the project.")
    with transaction.atomic():
        membership.left_at = timezone.now()
        membership.save(update_fields=["left_at"])
        record_project_activity(
            project=project,
            actor=actor,
            action="project.member_removed",
            summary=f"{membership.user.email} removed from the project.",
            metadata={"user_id": str(membership.user_id)},
            request=request,
        )
    return membership


def create_milestone(
    *,
    actor: User,
    project_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> Milestone:
    project = get_project(project_id)
    assert_can_manage_project(actor, project)
    payload = {key: value for key, value in data.items() if key in MILESTONE_WRITABLE_FIELDS}
    title = (payload.get("title") or "").strip()
    if not title:
        raise DomainError("Milestone title is required.")
    payload["title"] = title[:200]
    status_value = payload.get("status") or Milestone.Status.PENDING
    if status_value not in Milestone.Status.values:
        raise DomainError("Invalid milestone status.")
    payload["status"] = status_value
    with transaction.atomic():
        milestone = Milestone.objects.create(
            project=project,
            created_by=actor,
            **payload,
        )
        record_project_activity(
            project=project,
            actor=actor,
            action="project.milestone_created",
            summary=f"Milestone {milestone.title} created.",
            metadata={"milestone_id": str(milestone.id)},
            request=request,
        )
    return milestone


def update_milestone(
    *,
    actor: User,
    project_id: object,
    milestone_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> Milestone:
    project = get_project(project_id)
    assert_can_manage_project(actor, project)
    milestone = Milestone.objects.filter(pk=milestone_id, project=project).first()
    if milestone is None:
        raise NotFoundError("Milestone not found.")
    cleaned = {key: value for key, value in data.items() if key in MILESTONE_WRITABLE_FIELDS}
    if "title" in cleaned:
        title = (cleaned["title"] or "").strip()
        if not title:
            raise DomainError("Milestone title is required.")
        cleaned["title"] = title[:200]
    if "status" in cleaned and cleaned["status"] not in Milestone.Status.values:
        raise DomainError("Invalid milestone status.")
    changed = {
        field: value for field, value in cleaned.items() if getattr(milestone, field) != value
    }
    if not changed:
        return milestone
    with transaction.atomic():
        for field, value in changed.items():
            setattr(milestone, field, value)
        milestone.save(update_fields=[*changed.keys(), "updated_at"])
        record_project_activity(
            project=project,
            actor=actor,
            action="project.milestone_updated",
            summary=f"Milestone {milestone.title} updated.",
            metadata={"milestone_id": str(milestone.id), "changed_fields": sorted(changed)},
            request=request,
        )
    return milestone


def delete_milestone(
    *,
    actor: User,
    project_id: object,
    milestone_id: object,
    request: HttpRequest | None = None,
) -> None:
    project = get_project(project_id)
    assert_can_manage_project(actor, project)
    milestone = Milestone.objects.filter(pk=milestone_id, project=project).first()
    if milestone is None:
        raise NotFoundError("Milestone not found.")
    with transaction.atomic():
        title = milestone.title
        milestone_id_value = str(milestone.id)
        milestone.delete()
        record_project_activity(
            project=project,
            actor=actor,
            action="project.milestone_deleted",
            summary=f"Milestone {title} deleted.",
            metadata={"milestone_id": milestone_id_value},
            request=request,
        )


def _submission_answer_value(submission: Submission, key: str) -> Any:
    answer = submission.answers.filter(question_key=key).first()
    return answer.answer_json if answer is not None else None


def _parse_iso_date(value: Any):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _default_project_name(submission: Submission, answers: dict[str, Any]) -> str:
    project_type = answers.get("project_type")
    suffix = ""
    if isinstance(project_type, str):
        label = None
        for question in submission.template_version.questions.all():
            if question.key == "project_type":
                for option in question.options_json or []:
                    if isinstance(option, dict) and option.get("value") == project_type:
                        label = option.get("label")
                        break
                break
        if label:
            suffix = f" - {label}"
    return f"{submission.submitted_name}{suffix}"[:200]


def convert_submission_to_project(
    *,
    actor: User,
    submission_id: object,
    overrides: dict[str, Any] | None = None,
    request: HttpRequest | None = None,
) -> Project:
    """Create one project from an accepted submission. Cannot run twice."""
    _assert_team_admin(
        actor,
        "Only an Administrator or Co-Administrator can convert submissions to projects.",
    )
    overrides = overrides or {}
    with transaction.atomic():
        submission = (
            Submission.objects.select_for_update()
            .select_related("client", "template_version__template")
            .filter(pk=submission_id)
            .first()
        )
        if submission is None:
            raise NotFoundError("Submission not found.")
        if Project.objects.filter(source_submission=submission).exists():
            raise ConflictError("This submission has already been converted to a project.")
        if submission.status != Submission.Status.ACCEPTED:
            raise DomainError("Only accepted submissions can be converted to a project.")
        if submission.client_id is None:
            raise DomainError("Accept the submission and link a client before converting it.")

        answer_keys = (
            "project_type",
            "project_details",
            "estimated_budget",
            "timeline_start",
            "timeline_end",
            "features",
        )
        answers: dict[str, Any] = {}
        for key in answer_keys:
            value = _submission_answer_value(submission, key)
            if value is not None:
                answers[key] = value

        details = answers.get("project_details")
        timeline_start = _parse_iso_date(answers.get("timeline_start"))
        timeline_end = _parse_iso_date(answers.get("timeline_end"))
        default_data: dict[str, Any] = {
            "client": submission.client,
            "source_submission": submission,
            "name": _default_project_name(submission, answers),
            "description": details if isinstance(details, str) else "",
            "start_date": timeline_start,
            "target_end_date": timeline_end,
            "status": Project.Status.DRAFT,
            "priority": Project.Priority.MEDIUM,
        }
        for field in PROJECT_WRITABLE_FIELDS | {"status"}:
            if field in overrides:
                default_data[field] = overrides[field]

        project = create_project(actor=actor, data=default_data, request=request)
        submission.status = Submission.Status.CONVERTED
        submission.reviewed_by = actor
        submission.reviewed_at = timezone.now()
        submission.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
        record_audit_event(
            action="client_request.converted",
            target_type="client_request_submission",
            target_id=submission.id,
            actor=actor,
            after={"status": submission.status, "project_id": str(project.id)},
            request=request,
        )
        record_client_activity(
            client=submission.client,
            actor=actor,
            action="client.request_converted",
            summary=f"Request converted to project {project.name}.",
            metadata={"submission_id": str(submission.id), "project_id": str(project.id)},
            request=request,
        )
    return get_project(project.id)
