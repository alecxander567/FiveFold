"""Project showcase serializers."""

from rest_framework import serializers

from apps.portfolio.models import ProjectShowcase
from apps.projects.models import Project


class ProjectShowcaseSerializer(serializers.ModelSerializer):
    project_name = serializers.SerializerMethodField()
    submitted_by_email = serializers.SerializerMethodField()
    reviewed_by_email = serializers.SerializerMethodField()
    client_consent_recorded_by_email = serializers.SerializerMethodField()

    class Meta:
        model = ProjectShowcase
        fields = [
            "id",
            "project",
            "project_name",
            "public_title",
            "public_summary",
            "challenge",
            "solution",
            "technology_tags",
            "cover_image_key",
            "public_url",
            "status",
            "client_identifying_content",
            "client_consent_recorded",
            "client_consent_reference",
            "client_consent_recorded_by",
            "client_consent_recorded_by_email",
            "client_consent_recorded_at",
            "submitted_by",
            "submitted_by_email",
            "submitted_at",
            "reviewed_by",
            "reviewed_by_email",
            "reviewed_at",
            "review_notes",
            "published_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_project_name(self, obj: ProjectShowcase) -> str:
        return obj.project.name

    def get_submitted_by_email(self, obj: ProjectShowcase) -> str | None:
        return obj.submitted_by.email if obj.submitted_by else None

    def get_reviewed_by_email(self, obj: ProjectShowcase) -> str | None:
        return obj.reviewed_by.email if obj.reviewed_by else None

    def get_client_consent_recorded_by_email(self, obj: ProjectShowcase) -> str | None:
        return obj.client_consent_recorded_by.email if obj.client_consent_recorded_by else None


class ProjectShowcaseCreateSerializer(serializers.Serializer):
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all())
    public_title = serializers.CharField(max_length=200, required=False, allow_blank=True)
    public_summary = serializers.CharField(required=False, allow_blank=True)
    challenge = serializers.CharField(required=False, allow_blank=True)
    solution = serializers.CharField(required=False, allow_blank=True)
    technology_tags = serializers.ListField(
        child=serializers.CharField(max_length=40, allow_blank=True),
        required=False,
    )
    cover_image_key = serializers.CharField(max_length=255, required=False, allow_blank=True)
    public_url = serializers.URLField(required=False, allow_blank=True)


class ProjectShowcaseUpdateSerializer(serializers.Serializer):
    public_title = serializers.CharField(max_length=200, required=False, allow_blank=True)
    public_summary = serializers.CharField(required=False, allow_blank=True)
    challenge = serializers.CharField(required=False, allow_blank=True)
    solution = serializers.CharField(required=False, allow_blank=True)
    technology_tags = serializers.ListField(
        child=serializers.CharField(max_length=40, allow_blank=True),
        required=False,
    )
    cover_image_key = serializers.CharField(max_length=255, required=False, allow_blank=True)
    public_url = serializers.URLField(required=False, allow_blank=True)


class ShowcaseRejectSerializer(serializers.Serializer):
    review_notes = serializers.CharField(required=False, allow_blank=True)

    def validate_review_notes(self, value: str) -> str:
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("Review notes are required when rejecting.")
        return value


class ClientConsentSerializer(serializers.Serializer):
    client_identifying_content = serializers.BooleanField(required=False)
    client_consent_recorded = serializers.BooleanField(required=False)
    client_consent_reference = serializers.CharField(required=False, allow_blank=True)
