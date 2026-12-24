import uuid

from django.conf import settings
from django.db import models


class NotificationPreference(models.Model):
    """Per-user notification preference for an event type.

    Preferences are stored now and used when preference-aware delivery is added
    in Phase 5. Mandatory team-wide client-request alerts always notify all
    active members, as required by the project rules.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preferences",
    )
    event_type = models.CharField(max_length=100)
    in_app_enabled = models.BooleanField(default=True)
    email_enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("event_type",)
        verbose_name = "notification preference"
        verbose_name_plural = "notification preferences"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "event_type"],
                name="unique_notification_preference_per_user_event",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user_id}:{self.event_type}"
