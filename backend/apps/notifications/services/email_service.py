"""Email outbox delivery.

Delivery records are created inside the business transaction. Sending happens
after commit or from the retry management command, so an email failure never
rolls back a committed business action and retries never create duplicate
records (``event_key`` is unique).
"""

import logging
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.notifications.models import EmailDelivery
from apps.notifications.services import brevo_email_adapter
from apps.notifications.services.email_templates import render_email, render_email_html

logger = logging.getLogger(__name__)

RETRY_BASE_SECONDS = 300
MAX_RETRY_SECONDS = 86400
MAX_LAST_ERROR_LENGTH = 500


def queue_email(
    *,
    event_key: str,
    recipient_email: str,
    template_key: str,
    context: dict[str, Any] | None = None,
) -> EmailDelivery:
    """Create one delivery record per event and recipient, idempotently."""
    defaults = {
        "recipient_email": recipient_email,
        "template_key": template_key,
        "context_json": context or {},
    }
    try:
        delivery, _created = EmailDelivery.objects.get_or_create(
            event_key=event_key,
            defaults=defaults,
        )
    except IntegrityError:
        delivery = EmailDelivery.objects.get(event_key=event_key)
    return delivery


def _send_local_email(
    *,
    subject: str,
    body: str,
    recipient_email: str,
    html_body: str | None,
) -> None:
    if html_body:
        message = EmailMultiAlternatives(
            subject,
            body,
            settings.DEFAULT_FROM_EMAIL,
            [recipient_email],
        )
        message.attach_alternative(html_body, "text/html")
        message.send(fail_silently=False)
        return
    send_mail(
        subject,
        body,
        settings.DEFAULT_FROM_EMAIL,
        [recipient_email],
        fail_silently=False,
    )


def deliver_email(delivery_id: object) -> EmailDelivery | None:
    """Send one queued delivery and record the outcome.

    Already-sent deliveries are never sent again. A failure marks the delivery
    failed with a retry time; the exception is logged without message content.
    """
    existing = EmailDelivery.objects.filter(pk=delivery_id).first()
    if existing is None or existing.status == EmailDelivery.Status.SENT:
        return existing

    with transaction.atomic():
        locked = EmailDelivery.objects.select_for_update().get(pk=delivery_id)
        if locked.status == EmailDelivery.Status.PROCESSING:
            return locked
        locked.status = EmailDelivery.Status.PROCESSING
        locked.attempt_count += 1
        locked.save(update_fields=["status", "attempt_count", "updated_at"])

    try:
        context = locked.context_json or {}
        subject, body = render_email(locked.template_key, context)
        html_body = render_email_html(locked.template_key, context)
        if (getattr(settings, "BREVO_API_KEY", "") or "").strip():
            brevo_email_adapter.send_email(
                recipient_email=locked.recipient_email,
                subject=subject,
                body=body,
                html_body=html_body,
            )
        else:
            _send_local_email(
                subject=subject,
                body=body,
                recipient_email=locked.recipient_email,
                html_body=html_body,
            )
    except Exception as exc:  # noqa: BLE001 - keep business commits intact
        delay = min(RETRY_BASE_SECONDS * locked.attempt_count, MAX_RETRY_SECONDS)
        EmailDelivery.objects.filter(pk=locked.pk).update(
            status=EmailDelivery.Status.FAILED,
            last_error=f"{type(exc).__name__}: {exc}"[:MAX_LAST_ERROR_LENGTH],
            next_attempt_at=timezone.now() + timedelta(seconds=delay),
            updated_at=timezone.now(),
        )
        logger.warning(
            "Email delivery %s failed on attempt %s.",
            locked.pk,
            locked.attempt_count,
        )
        locked.refresh_from_db()
        return locked

    EmailDelivery.objects.filter(pk=locked.pk).update(
        status=EmailDelivery.Status.SENT,
        sent_at=timezone.now(),
        last_error="",
        next_attempt_at=None,
        updated_at=timezone.now(),
    )
    locked.refresh_from_db()
    return locked
