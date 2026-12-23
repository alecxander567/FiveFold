import uuid

from django.db import models

from .client import Client


class ClientContact(models.Model):
    """A contact person belonging to a client."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name="contacts",
    )
    name = models.CharField(max_length=150)
    role = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-is_primary", "name")
        verbose_name = "client contact"
        verbose_name_plural = "client contacts"
        indexes = [
            models.Index(fields=["client", "is_primary"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.client})"
