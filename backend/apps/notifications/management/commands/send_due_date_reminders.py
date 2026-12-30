"""Send due-soon and overdue task reminders to assignees.

Reminder policy:
- One due-soon reminder per task and assignee for each due date, sent when the
  task is due within ``TASK_DUE_SOON_DAYS`` (default 2).
- One overdue notice per task and assignee for each due date, sent when the due
  date has passed.
- Tasks in Done, Cancelled, or In Review, and tasks on archived or cancelled
  projects, are skipped.
- Reminder records use unique keys, so running the command again does not
  create duplicate in-app notifications or email deliveries.
"""

from datetime import date, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.notifications.models import EmailDelivery
from apps.notifications.services.notification_service import notify_user
from apps.tasks.models import Task

SKIPPED_STATUSES = (Task.Status.DONE, Task.Status.CANCELLED, Task.Status.IN_REVIEW)
SKIPPED_PROJECT_STATUSES = ("archived", "cancelled")


class Command(BaseCommand):
    help = "Queue due-soon and overdue task reminders for assignees."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--date",
            dest="as_of",
            default=None,
            help="Run reminders for this ISO date (default: today in the project time zone).",
        )

    def handle(self, *args, **options) -> None:
        today = self._resolve_today(options.get("as_of"))
        due_soon_days = max(0, int(getattr(settings, "TASK_DUE_SOON_DAYS", 2)))
        window_end = today + timedelta(days=due_soon_days)

        tasks = (
            Task.objects.select_related("project", "assignee")
            .filter(
                assignee__isnull=False,
                due_date__isnull=False,
                due_date__lte=window_end,
            )
            .exclude(status__in=SKIPPED_STATUSES)
            .exclude(project__status__in=SKIPPED_PROJECT_STATUSES)
            .order_by("due_date", "created_at")
        )

        queued = 0
        for task in tasks:
            from apps.accounts.api.permissions import user_is_approved_member
            from apps.tasks.services.task_service import can_view_task

            if not user_is_approved_member(task.assignee) or not can_view_task(task.assignee, task):
                continue
            overdue = task.due_date < today
            event_type = "task.overdue" if overdue else "task.due_soon"
            template_key = "task_overdue" if overdue else "task_due_soon"
            event_key = f"{event_type}:{task.id}:{task.assignee_id}:{task.due_date.isoformat()}"
            if EmailDelivery.objects.filter(event_key=event_key).exists():
                continue
            notify_user(
                recipient=task.assignee,
                event_type=event_type,
                title=(
                    f"Task overdue: {task.title}" if overdue else f"Task due soon: {task.title}"
                ),
                body=(
                    f"Task {task.title} in project {task.project.name} "
                    f"is {'overdue' if overdue else 'due soon'} "
                    f"(due {task.due_date.isoformat()})."
                ),
                target_type="task",
                target_id=str(task.id),
                email_template_key=template_key,
                email_context={
                    "task_title": task.title,
                    "project_name": task.project.name,
                    "due_date": task.due_date.isoformat(),
                },
                email_event_key=event_key,
                dedupe_key=event_key,
            )
            queued += 1

        self.stdout.write(
            self.style.SUCCESS(f"Queued {queued} task reminder(s) as of {today.isoformat()}.")
        )

    def _resolve_today(self, value: str | None) -> date:
        if value:
            return date.fromisoformat(value)
        return timezone.localdate()
