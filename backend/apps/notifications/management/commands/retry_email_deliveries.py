"""Retry pending and failed email deliveries that are due.

The command is idempotent: delivered rows are never sent again and each
delivery record is processed once per run.
"""

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from apps.notifications.models import EmailDelivery
from apps.notifications.services.email_service import deliver_email


class Command(BaseCommand):
    help = "Retry pending or failed email deliveries that are due."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--limit",
            type=int,
            default=100,
            help="Maximum number of delivery records to process in this run.",
        )

    def handle(self, *args, **options) -> None:
        now = timezone.now()
        limit = max(1, int(options["limit"]))
        delivery_ids = list(
            EmailDelivery.objects.filter(
                status__in=[EmailDelivery.Status.PENDING, EmailDelivery.Status.FAILED]
            )
            .filter(Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now))
            .order_by("created_at")
            .values_list("id", flat=True)[:limit]
        )

        sent = 0
        failed = 0
        for delivery_id in delivery_ids:
            delivery = deliver_email(delivery_id)
            if delivery is None:
                continue
            if delivery.status == EmailDelivery.Status.SENT:
                sent += 1
            else:
                failed += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Processed {len(delivery_ids)} email delivery record(s): "
                f"{sent} sent, {failed} failed."
            )
        )
