"""In-app notification and email fan-out services."""

from typing import Any

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.accounts.models import MemberProfile, User
from apps.notifications.models import EmailDelivery, Notification, NotificationPreference
from apps.notifications.services.email_service import deliver_email, queue_email


def get_active_team_recipients() -> QuerySet[User]:
    """Active users with approved team access (Administrators included)."""
    return (
        User.objects.filter(is_active=True)
        .filter(
            Q(role=User.Role.ADMIN)
            | Q(profile__approval_status=MemberProfile.ApprovalStatus.APPROVED)
        )
        .distinct()
        .order_by("email")
    )


def create_notification(
    *,
    recipient: User,
    event_type: str,
    title: str,
    body: str = "",
    target_type: str = "",
    target_id: str = "",
    dedupe_key: str | None = None,
) -> Notification:
    return Notification.objects.create(
        recipient=recipient,
        event_type=event_type,
        title=title,
        body=body,
        target_type=target_type,
        target_id=str(target_id or ""),
        dedupe_key=dedupe_key,
    )


def mark_notification_read(*, notification: Notification) -> Notification:
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])
    return notification


def mark_all_notifications_read(*, user: User) -> int:
    return Notification.objects.filter(
        recipient=user,
        read_at__isnull=True,
    ).update(read_at=timezone.now())


def _schedule_delivery(delivery: EmailDelivery) -> None:
    if delivery.status in (EmailDelivery.Status.SENT, EmailDelivery.Status.CANCELLED):
        return
    delivery_id = delivery.id
    transaction.on_commit(lambda delivery_id=delivery_id: deliver_email(delivery_id))


def queue_event_email(
    *,
    event_key: str,
    recipient_email: str,
    template_key: str,
    context: dict[str, Any] | None = None,
) -> EmailDelivery:
    """Queue one email delivery and schedule sending after commit."""
    delivery = queue_email(
        event_key=event_key,
        recipient_email=recipient_email,
        template_key=template_key,
        context=context,
    )
    _schedule_delivery(delivery)
    return delivery


def _preference_flags(recipient: User, event_type: str) -> tuple[bool, bool]:
    """Return effective (in_app_enabled, email_enabled) for one event."""
    preference = NotificationPreference.objects.filter(
        user=recipient,
        event_type=event_type,
    ).first()
    if preference is None:
        return True, True
    return preference.in_app_enabled, preference.email_enabled


def notify_user(
    *,
    recipient: User,
    event_type: str,
    title: str,
    body: str = "",
    target_type: str = "",
    target_id: str = "",
    email_template_key: str | None = None,
    email_context: dict[str, Any] | None = None,
    email_event_key: str | None = None,
    dedupe_key: str | None = None,
    respect_preferences: bool = True,
) -> Notification | None:
    """Create one in-app notification and, when given, one email delivery.

    Preferences control email for task, project and calendar updates, while
    these notices remain available in-app. A
    ``dedupe_key`` makes the in-app record idempotent: an existing record means
    the event was already delivered.
    """
    if event_type.startswith("task.") and target_type == "task":
        from uuid import UUID

        from apps.tasks.models import Task
        from apps.tasks.services.task_service import can_view_task

        try:
            scoped_task = (
                Task.objects.select_related("project").filter(pk=UUID(str(target_id))).first()
            )
        except (ValueError, TypeError):
            scoped_task = None
        if scoped_task and not can_view_task(recipient, scoped_task):
            return None
    if dedupe_key:
        existing = Notification.objects.filter(dedupe_key=dedupe_key).first()
        if existing is not None:
            return existing

    in_app_enabled = True
    email_enabled = True
    if respect_preferences:
        in_app_enabled, email_enabled = _preference_flags(recipient, event_type)
    # Workspace notices remain in-app; preferences control the email channel.
    if event_type.startswith(("task.", "project.", "calendar.")):
        in_app_enabled = True

    notification: Notification | None = None
    if in_app_enabled:
        notification = create_notification(
            recipient=recipient,
            event_type=event_type,
            title=title,
            body=body,
            target_type=target_type,
            target_id=target_id,
            dedupe_key=dedupe_key,
        )
    if email_template_key and email_enabled:
        context = dict(email_context or {})
        if event_type.startswith(("task.", "project.", "calendar.")):
            context.update(
                workspace_recipient_id=str(recipient.id), workspace_event_type=event_type
            )
            if target_type == "task":
                from uuid import UUID

                from apps.tasks.models import Task

                try:
                    task = Task.objects.filter(pk=UUID(str(target_id))).first()
                except (ValueError, TypeError):
                    task = None
                if task:
                    context["workspace_task_id"] = str(task.id)
                    context["workspace_project_id"] = str(task.project_id)
            elif target_type == "project":
                context["workspace_project_id"] = str(target_id)
        delivery = queue_email(
            event_key=email_event_key or f"{event_type}:{target_id}:{recipient.id}",
            recipient_email=recipient.email,
            template_key=email_template_key,
            context=context,
        )
        _schedule_delivery(delivery)
    return notification


def notify_team(
    *,
    event_type: str,
    title: str,
    body: str = "",
    target_type: str = "",
    target_id: str = "",
    email_template_key: str,
    email_context: dict[str, Any] | None = None,
) -> list[Notification]:
    """Notify every active team member with one in-app record and one email.

    Mandatory team-wide client-request announcements ignore preferences by
    design. Delivery is idempotent per event and recipient.
    """
    notifications: list[Notification] = []
    for recipient in get_active_team_recipients():
        notification = notify_user(
            recipient=recipient,
            event_type=event_type,
            title=title,
            body=body,
            target_type=target_type,
            target_id=target_id,
            email_template_key=email_template_key,
            email_context=email_context,
            respect_preferences=False,
        )
        if notification is not None:
            notifications.append(notification)
    return notifications
