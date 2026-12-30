from django.db.models import Q, QuerySet

from apps.notifications.models import Notification


def get_notifications_queryset(
    *,
    recipient_id: object,
    unread: bool = False,
) -> QuerySet[Notification]:
    queryset = Notification.objects.filter(recipient_id=recipient_id)
    from apps.accounts.models import User
    from apps.projects.selectors.project_selectors import get_projects_queryset
    from apps.tasks.selectors.task_selectors import get_tasks_queryset
    from apps.workspace.services import visible_events

    user = User.objects.get(pk=recipient_id)
    projects = [str(pk) for pk in get_projects_queryset(user=user).values_list("pk", flat=True)]
    tasks = [str(pk) for pk in get_tasks_queryset(user=user).values_list("pk", flat=True)]
    events = [str(pk) for pk in visible_events(user).values_list("pk", flat=True)]
    for target_type, ids in (("project", projects), ("task", tasks), ("calendar_event", events)):
        queryset = queryset.filter(~Q(target_type=target_type) | Q(target_id__in=ids))
    if unread:
        queryset = queryset.filter(read_at__isnull=True)
    return queryset.order_by("-created_at")
