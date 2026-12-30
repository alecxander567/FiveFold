"""Project activity timeline and audit recording."""

from typing import Any

from django.http import HttpRequest

from apps.audit.services import record_audit_event
from apps.projects.models import Project, ProjectActivity


def record_project_activity(
    *,
    project: Project,
    actor,
    action: str,
    summary: str = "",
    metadata: dict[str, Any] | None = None,
    request: HttpRequest | None = None,
) -> ProjectActivity:
    """Record a readable project timeline event and mirror it to the audit log.

    ``metadata`` must contain only safe, non-secret values (ids, field names,
    statuses). Never pass tokens, passwords, or private note bodies.
    """
    safe_metadata = metadata or {}
    activity = ProjectActivity.objects.create(
        project=project,
        actor=actor,
        action=action,
        summary=summary,
        metadata=safe_metadata,
    )
    record_audit_event(
        action=action,
        target_type="project",
        target_id=project.id,
        actor=actor,
        after={"summary": summary, **safe_metadata} or None,
        request=request,
    )
    from apps.workspace.services import notify_project_activity

    notify_project_activity(activity)
    return activity
