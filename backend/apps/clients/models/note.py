import uuid

from django.conf import settings
from django.db import models

from .client import Client


class ClientNote(models.Model):
    """Private internal note about a client. Never expose on public endpoints."""

    class Visibility(models.TextChoices):
        INTERNAL = "internal", "Internal"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name="notes",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="client_notes",
    )
    body = models.TextField()
    visibility = models.CharField(
        max_length=20,
        choices=Visibility.choices,
        default=Visibility.INTERNAL,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "client note"
        verbose_name_plural = "client notes"

    def __str__(self) -> str:
        return f"Note on {self.client} ({self.created_at:%Y-%m-%d})"
