"""Notification preference services."""

from apps.accounts.models import User
from apps.notifications.models import NotificationPreference
from common.exceptions import DomainError

# Event types a member may tune. Mandatory team-wide client-request alerts are
# intentionally excluded because they always notify every active member.
PREFERENCE_EVENT_TYPES = (
    "task.assigned",
    "task.reassigned",
    "task.completion_approved",
    "task.completion_declined",
    "task.due_soon",
    "task.overdue",
    "project.member_added",
    "project.member_updated",
    "project.member_removed",
    "project.status_changed",
    "project.schedule_changed",
    "project.milestone_changed",
    "calendar.created",
    "calendar.rescheduled",
    "calendar.cancelled",
)


def get_user_preferences(*, user: User) -> list[dict]:
    """Return every supported event type with the user's effective setting."""
    stored = {
        preference.event_type: preference
        for preference in NotificationPreference.objects.filter(user=user)
    }
    result: list[dict] = []
    for event_type in PREFERENCE_EVENT_TYPES:
        preference = stored.get(event_type)
        result.append(
            {
                "event_type": event_type,
                "in_app_enabled": True,
                "email_enabled": preference.email_enabled if preference else True,
            }
        )
    return result


def update_user_preference(
    *,
    user: User,
    event_type: str,
    in_app_enabled: bool | None = None,
    email_enabled: bool | None = None,
) -> NotificationPreference:
    if event_type not in PREFERENCE_EVENT_TYPES:
        raise DomainError("Unknown notification event type.")
    preference, _created = NotificationPreference.objects.get_or_create(
        user=user,
        event_type=event_type,
    )
    changed_fields: list[str] = []
    if not preference.in_app_enabled:
        preference.in_app_enabled = True
        changed_fields.append("in_app_enabled")
    if email_enabled is not None and preference.email_enabled != email_enabled:
        preference.email_enabled = email_enabled
        changed_fields.append("email_enabled")
    if changed_fields:
        preference.save(update_fields=[*changed_fields, "updated_at"])
    return preference
