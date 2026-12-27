import uuid

from django.conf import settings
from django.db import models

from .status import ShowcaseStatus


class ProjectShowcase(models.Model):
    """Public-safe draft and review record for a project.

    Publishing client-identifying content requires recorded client consent.
    """

    Status = ShowcaseStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.OneToOneField(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="showcase",
    )
    public_title = models.CharField(max_length=200, blank=True)
    public_summary = models.TextField(blank=True)
    challenge = models.TextField(blank=True)
    solution = models.TextField(blank=True)
    technology_tags = models.JSONField(default=list, blank=True)
    cover_image_key = models.CharField(max_length=255, blank=True)
    public_url = models.URLField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=ShowcaseStatus.choices,
        default=ShowcaseStatus.DRAFT,
        db_index=True,
    )
    client_identifying_content = models.BooleanField(default=False)
    client_consent_recorded = models.BooleanField(default=False)
    client_consent_reference = models.TextField(blank=True)
    client_consent_recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="recorded_client_consents",
    )
    client_consent_recorded_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="submitted_project_showcases",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_project_showcases",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "project showcase"
        verbose_name_plural = "project showcases"
        indexes = [
            models.Index(fields=["status", "published_at"]),
        ]

    def __str__(self) -> str:
        return self.public_title or str(self.project_id)
