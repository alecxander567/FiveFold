import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from .form_link import FormLink
from .template import TemplateVersion


class Submission(models.Model):
    """One client inquiry submitted through the website form or a form link.

    The submitter contact fields are snapshots so the original submission stays
    accurate even when it is later linked to an existing or new client.
    """

    class Status(models.TextChoices):
        NEW = "new", "New"
        REVIEWING = "reviewing", "Reviewing"
        NEEDS_CLARIFICATION = "needs_clarification", "Needs clarification"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        CONVERTED = "converted", "Converted"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    form_link = models.ForeignKey(
        FormLink,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="submissions",
    )
    template_version = models.ForeignKey(
        TemplateVersion,
        on_delete=models.PROTECT,
        related_name="submissions",
    )
    client = models.ForeignKey(
        "clients.Client",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="request_submissions",
    )
    submitted_name = models.CharField(max_length=200)
    submitted_email = models.EmailField(blank=True)
    submitted_phone = models.CharField(max_length=30, blank=True)
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True,
    )
    submitted_at = models.DateTimeField(default=timezone.now, db_index=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_request_submissions",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-submitted_at",)
        verbose_name = "submission"
        verbose_name_plural = "submissions"
        indexes = [
            models.Index(fields=["status", "submitted_at"]),
            models.Index(fields=["client", "submitted_at"]),
        ]

    def __str__(self) -> str:
        return f"Submission from {self.submitted_name} ({self.status})"

    @property
    def is_website_submission(self) -> bool:
        return self.form_link_id is None
