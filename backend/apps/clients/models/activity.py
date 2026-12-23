import uuid

from django.conf import settings
from django.db import models

from .client import Client


class ClientActivity(models.Model):
    """User-facing timeline event for a client.

    This is the readable activity history, not the security audit log. Audit
    events are stored separately in the audit app.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name="activities",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="client_activities",
    )
    action = models.CharField(max_length=100, db_index=True)
    summary = models.CharField(max_length=255, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "client activity"
        verbose_name_plural = "client activities"
        indexes = [
            models.Index(fields=["client", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.action} ({self.client_id})"
