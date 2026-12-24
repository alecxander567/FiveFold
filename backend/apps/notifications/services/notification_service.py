"""In-app notification and email fan-out services."""

from typing import Any

from django.db import transaction
from django.db.models import Q, QuerySet

from apps.accounts.models import MemberProfile, User
from apps.notifications.models import EmailDelivery, Notification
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
) -> Notification:
    return Notification.objects.create(
        recipient=recipient,
        event_type=event_type,
        title=title,
        body=body,
        target_type=target_type,
        target_id=str(target_id or ""),
    )


def _schedule_delivery(delivery: EmailDelivery) -> None:
    if delivery.status == EmailDelivery.Status.SENT:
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
) -> Notification:
    """Create one in-app notification and, when given, one email delivery."""
    notification = create_notification(
        recipient=recipient,
        event_type=event_type,
        title=title,
        body=body,
        target_type=target_type,
        target_id=target_id,
    )
    if email_template_key:
        delivery = queue_email(
            event_key=f"{event_type}:{target_id}:{recipient.id}",
            recipient_email=recipient.email,
            template_key=email_template_key,
            context=email_context,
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
        notifications.append(
            notify_user(
                recipient=recipient,
                event_type=event_type,
                title=title,
                body=body,
                target_type=target_type,
                target_id=target_id,
                email_template_key=email_template_key,
                email_context=email_context,
            )
        )
    return notifications
