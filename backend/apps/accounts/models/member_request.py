import uuid

from django.conf import settings
from django.db import models


class MemberRequest(models.Model):
    """Join request submitted by a person who already has an account."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="member_requests",
    )
    message = models.TextField(blank=True)
    portfolio_url = models.URLField(blank=True)
    portfolio_file_key = models.CharField(max_length=255, blank=True)
    resume_file_key = models.CharField(max_length=255, blank=True)
    pending_user_key = models.UUIDField(null=True, blank=True, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_member_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "member request"
        verbose_name_plural = "member requests"

    def __str__(self) -> str:
        return f"{self.user_id} ({self.status})"
