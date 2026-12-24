from django.db.models import QuerySet

from apps.notifications.models import Notification


def get_notifications_queryset(
    *,
    recipient_id: object,
    unread: bool = False,
) -> QuerySet[Notification]:
    queryset = Notification.objects.filter(recipient_id=recipient_id)
    if unread:
        queryset = queryset.filter(read_at__isnull=True)
    return queryset.order_by("-created_at")
