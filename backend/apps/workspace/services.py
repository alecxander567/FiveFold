"""Scoped workspace data, calendar mutations and occurrence-based notifications."""

import uuid
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.accounts.models import User
from apps.notifications.services.notification_service import get_active_team_recipients, notify_user
from apps.projects.models import Milestone, ProjectActivity
from apps.projects.selectors.project_selectors import get_projects_queryset
from apps.projects.services.project_service import assert_can_manage_project
from apps.tasks.selectors.task_selectors import get_tasks_queryset
from apps.workspace.models import CalendarEvent
from common.exceptions import DomainError, NotFoundError, PermissionDeniedError

MANILA = ZoneInfo("Asia/Manila")
ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)


def project_audience(project):
    return (
        get_active_team_recipients()
        .filter(
            Q(project_memberships__project=project, project_memberships__left_at__isnull=True)
            | Q(pk=project.project_lead_id)
        )
        .distinct()
    )


def notify_audience(
    *,
    audience,
    occurrence,
    event_type,
    title,
    body,
    project=None,
    target_type="project",
    target_id="",
):
    for recipient in audience:
        key = f"{event_type}:{occurrence}:{recipient.id}"
        notify_user(
            recipient=recipient,
            event_type=event_type,
            title=title,
            body=body,
            target_type=target_type,
            target_id=str(target_id),
            dedupe_key=key,
            email_event_key=key,
            email_template_key="workspace_update",
            email_context={
                "title": title,
                "message": body,
                "workspace_recipient_id": str(recipient.id),
                "workspace_project_id": str(project.id) if project else "",
                "workspace_event_type": event_type,
            },
        )


def notify_project_activity(activity):
    action = activity.action
    if action == "project.updated":
        fields = set(activity.metadata.get("changed_fields", []))
        if not fields.intersection({"start_date", "target_end_date", "project_lead"}):
            return
        event_type = "project.schedule_changed"
    elif action.startswith("project.milestone_"):
        event_type = "project.milestone_changed"
    elif action in {"project.status_changed", "project.archived", "project.restored"}:
        event_type = "project.status_changed"
    elif action in {"project.member_added", "project.member_updated", "project.member_removed"}:
        event_type = action
    else:
        return
    notify_audience(
        audience=project_audience(activity.project),
        occurrence=activity.id,
        event_type=event_type,
        title=f"Project update: {activity.project.name}",
        body=activity.summary,
        project=activity.project,
        target_id=activity.project_id,
    )


def visible_events(user):
    projects = get_projects_queryset(user=user)
    return CalendarEvent.objects.select_related("project").filter(
        Q(project__isnull=True) | Q(project__in=projects)
    )


def can_manage_event(user, event):
    return user.role in ADMIN_ROLES or (
        event.project_id is not None and event.project.project_lead_id == user.id
    )


def event_data(event, user):
    return {
        "id": str(event.id),
        "source": "event",
        "title": event.title,
        "details": event.details,
        "project": str(event.project_id) if event.project_id else None,
        "project_name": event.project.name if event.project_id else "Team-wide",
        "start": event.starts_at.isoformat(),
        "end": event.ends_at.isoformat(),
        "all_day": event.all_day,
        "cancelled": event.cancelled,
        "can_manage": can_manage_event(user, event),
    }


def save_event(*, actor, data, event_id=None):
    with transaction.atomic():
        event = None
        if event_id:
            event = (
                CalendarEvent.objects.select_for_update(of=("self",))
                .select_related("project")
                .filter(
                    pk=event_id,
                )
                .first()
            )
            if event is None:
                raise NotFoundError("Event not found.")
            if not can_manage_event(actor, event):
                raise PermissionDeniedError("You cannot manage this event.")
            if "project" in data and data["project"] != event.project:
                raise DomainError(
                    "An event's audience cannot change. Cancel it and create a new event."
                )
        project = data.get("project", event.project if event else None)
        if project is None:
            if actor.role not in ADMIN_ROLES:
                raise PermissionDeniedError(
                    "Only Administrators or Co-Administrators manage team events."
                )
        else:
            assert_can_manage_project(actor, project)
        starts_at = data.get("starts_at", event.starts_at if event else None)
        ends_at = data.get("ends_at", event.ends_at if event else None)
        if starts_at is None or ends_at is None or ends_at <= starts_at:
            raise DomainError("The event end must be after its start.")
        all_day = data.get("all_day", event.all_day if event else False)
        if all_day and any(
            value.astimezone(MANILA).time().replace(tzinfo=None) != time.min
            for value in (starts_at, ends_at)
        ):
            raise DomainError("All-day events must start and end at midnight in Manila.")
        title = data.get("title", event.title if event else "").strip()
        if not title:
            raise DomainError("An event title is required.")
        changed = not event or any(getattr(event, key) != value for key, value in data.items())
        if not changed:
            return event
        action = "created" if event is None else "updated"
        if event and any(
            key in data and getattr(event, key) != data[key]
            for key in ("starts_at", "ends_at", "all_day")
        ):
            action = "rescheduled"
        if event and data.get("cancelled") and not event.cancelled:
            action = "cancelled"
        if event and event.cancelled:
            raise DomainError("Cancelled events cannot be edited; create a new event.")
        if event is None:
            event = CalendarEvent(created_by=actor, project=project)
        for key, value in data.items():
            setattr(event, key, value)
        event.title = title
        event.save()
        if action != "updated":
            local_start = event.starts_at.astimezone(MANILA)
            audience = project_audience(project) if project else get_active_team_recipients()
            notify_audience(
                audience=audience,
                occurrence=uuid.uuid4(),
                event_type=f"calendar.{action}",
                title=f"Event {action}: {event.title}",
                body=f"{event.title} · {local_start:%Y-%m-%d %H:%M} Asia/Manila",
                project=project,
                target_type="calendar_event",
                target_id=event.id,
            )
        return event


def source_dates(user, start, end):
    projects = get_projects_queryset(user=user)
    items = []

    def add(source, obj, date, project, title):
        if date and start <= date <= end:
            items.append(
                {
                    "id": f"{source}:{obj.id}",
                    "source": source,
                    "title": title,
                    "project": str(project.id),
                    "project_name": project.name,
                    "start": date.isoformat(),
                    "end": date.isoformat(),
                    "all_day": True,
                    "cancelled": False,
                    "can_manage": False,
                    "details": "",
                }
            )

    for project in projects.filter(
        Q(start_date__range=(start, end)) | Q(target_end_date__range=(start, end))
    ).exclude(status__in=["archived", "cancelled"]):
        add("project-start", project, project.start_date, project, f"Start: {project.name}")
        add("project-deadline", project, project.target_end_date, project, f"Due: {project.name}")
    for task in (
        get_tasks_queryset(user=user)
        .filter(due_date__range=(start, end))
        .exclude(
            status__in=["done", "cancelled"],
        )
        .exclude(project__status__in=["archived", "cancelled"])
    ):
        add("task", task, task.due_date, task.project, task.title)
    for milestone in (
        Milestone.objects.select_related("project")
        .filter(
            project__in=projects,
            due_date__range=(start, end),
        )
        .exclude(status__in=["completed", "cancelled"])
        .exclude(
            project__status__in=["archived", "cancelled"],
        )
    ):
        add("milestone", milestone, milestone.due_date, milestone.project, milestone.title)
    return items


def calendar_feed(user, start, end):
    lower = datetime.combine(start, time.min, tzinfo=MANILA)
    upper = datetime.combine(end + timedelta(days=1), time.min, tzinfo=MANILA)
    items = source_dates(user, start, end)
    items.extend(
        event_data(event, user)
        for event in visible_events(user).filter(
            starts_at__lt=upper,
            ends_at__gt=lower,
        )
    )

    def sort_key(item):
        starts_at = datetime.fromisoformat(item["start"])
        if starts_at.tzinfo is None:
            starts_at = starts_at.replace(tzinfo=MANILA)
        return starts_at.astimezone(UTC), item["id"]

    return sorted(items, key=sort_key)


def overview_data(user):
    projects = get_projects_queryset(user=user)
    tasks = get_tasks_queryset(user=user)
    today = timezone.localtime(timezone.now(), MANILA).date()
    activity = (
        ProjectActivity.objects.filter(project__in=projects)
        .select_related(
            "project",
            "actor",
        )
        .order_by("-created_at")[:30]
    )
    return {
        "project_count": projects.count(),
        "task_count": tasks.count(),
        "task_statistics": dict(
            tasks.order_by().values_list("status").annotate(total=Count("pk", distinct=True))
        ),
        "projects": [
            {"id": str(row.id), "name": row.name, "summary": row.summary, "status": row.status}
            for row in projects[:10]
        ],
        "upcoming": sorted(
            source_dates(user, today, today + timedelta(days=30)), key=lambda item: item["start"]
        )[:20],
        "activity": [
            {
                "id": str(row.id),
                "project_name": row.project.name,
                "summary": row.summary,
                "action": row.action,
                "created_at": row.created_at.isoformat(),
            }
            for row in activity
        ],
    }
