import uuid

from django.conf import settings
from django.db import models

from .status import ShowcaseStatus


class MemberShowcase(models.Model):
    """Public-safe member profile and review record."""

    Status = ShowcaseStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="showcase",
    )
    public_name = models.CharField(max_length=150, blank=True)
    public_title = models.CharField(max_length=150, blank=True)
    public_bio = models.TextField(blank=True)
    skills = models.JSONField(default=list, blank=True)
    portfolio_url = models.URLField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=ShowcaseStatus.choices,
        default=ShowcaseStatus.DRAFT,
        db_index=True,
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="submitted_member_showcases",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_member_showcases",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "member showcase"
        verbose_name_plural = "member showcases"
        indexes = [
            models.Index(fields=["status", "published_at"]),
        ]

    def __str__(self) -> str:
        return self.public_name or str(self.user_id)
