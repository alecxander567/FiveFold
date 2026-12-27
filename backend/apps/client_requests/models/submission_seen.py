import uuid

from django.conf import settings
from django.db import models


class SubmissionSeenState(models.Model):
    """Per-member timestamp of when the submissions list was last opened."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="submission_seen_state",
    )
    last_seen_at = models.DateTimeField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "submission seen state"
        verbose_name_plural = "submission seen states"

    def __str__(self) -> str:
        return f"{self.user_id} ({self.last_seen_at})"
