import uuid

from django.conf import settings
from django.db import models


class Client(models.Model):
    """A client organization or individual the team works with."""

    class ClientType(models.TextChoices):
        INDIVIDUAL = "individual", "Individual"
        BUSINESS = "business", "Business"

    class Status(models.TextChoices):
        PROSPECT = "prospect", "Prospect"
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        ARCHIVED = "archived", "Archived"

    class ServiceType(models.TextChoices):
        WEBSITE = "website", "Website"
        MOBILE_APP = "mobile_app", "Mobile app"
        SOFTWARE = "software", "Custom software"
        UI_UX = "ui_ux", "UI/UX design"
        AUTOMATION = "automation", "Automation"
        IT_CONSULTING = "it_consulting", "IT consulting"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client_type = models.CharField(
        max_length=20,
        choices=ClientType.choices,
        default=ClientType.BUSINESS,
    )
    name = models.CharField(max_length=200, db_index=True)
    organization_name = models.CharField(max_length=200, blank=True)
    primary_email = models.EmailField(blank=True, db_index=True)
    primary_phone = models.CharField(max_length=30, blank=True, db_index=True)
    website = models.URLField(blank=True)
    industry = models.CharField(max_length=150, blank=True)
    service_type = models.CharField(
        max_length=20,
        choices=ServiceType.choices,
        default=ServiceType.OTHER,
        db_index=True,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PROSPECT,
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_clients",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "client"
        verbose_name_plural = "clients"
        indexes = [
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self) -> str:
        return self.organization_name or self.name

    @property
    def display_name(self) -> str:
        """Organization name when present, otherwise the contact/person name."""
        return self.organization_name or self.name
