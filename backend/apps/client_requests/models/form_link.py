import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from .template import TemplateVersion


class FormLink(models.Model):
    """A secure public link for one client or prospect.

    Only the SHA-256 hash of the token is stored. The raw token is shown once
    when the link is created.
    """

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        EXPIRED = "expired", "Expired"
        REVOKED = "revoked", "Revoked"
        EXHAUSTED = "exhausted", "Exhausted"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(
        "clients.Client",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="request_links",
    )
    template_version = models.ForeignKey(
        TemplateVersion,
        on_delete=models.PROTECT,
        related_name="form_links",
    )
    token_hash = models.CharField(max_length=64, unique=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_form_links",
    )
    expires_at = models.DateTimeField(db_index=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    max_submissions = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Maximum accepted submissions. Null means unlimited.",
    )
    submission_count = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "form link"
        verbose_name_plural = "form links"
        indexes = [
            models.Index(fields=["client", "status"]),
        ]

    def __str__(self) -> str:
        return f"FormLink {self.id} ({self.status})"

    @property
    def is_expired(self) -> bool:
        return self.expires_at <= timezone.now()
