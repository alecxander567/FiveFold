"""Form link input/output serializers."""

from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from apps.client_requests.models import FormLink, RequestTemplate, TemplateVersion
from apps.client_requests.services.link_service import build_form_url
from apps.clients.models import Client


class FormLinkCreateSerializer(serializers.Serializer):
    client = serializers.PrimaryKeyRelatedField(
        queryset=Client.objects.all(),
        required=False,
        allow_null=True,
    )
    template = serializers.PrimaryKeyRelatedField(
        queryset=RequestTemplate.objects.all(),
        required=False,
        allow_null=True,
    )
    template_version = serializers.PrimaryKeyRelatedField(
        queryset=TemplateVersion.objects.all(),
        required=False,
        allow_null=True,
    )
    expires_at = serializers.DateTimeField(required=False, allow_null=True)
    expires_in_days = serializers.IntegerField(required=False, min_value=1, max_value=365)
    max_submissions = serializers.IntegerField(
        required=False,
        min_value=1,
        allow_null=True,
        default=1,
        help_text="Maximum accepted submissions. Send null for unlimited.",
    )

    def validate(self, attrs: dict) -> dict:
        if attrs.get("template") and attrs.get("template_version"):
            raise serializers.ValidationError(
                {"template": "Choose either a template or a template_version, not both."}
            )
        if attrs.get("expires_at") and attrs.get("expires_in_days"):
            raise serializers.ValidationError(
                {"expires_at": "Use either expires_at or expires_in_days, not both."}
            )
        expires_at = attrs.get("expires_at")
        if expires_at is not None and timezone.is_naive(expires_at):
            attrs["expires_at"] = timezone.make_aware(expires_at, timezone.get_current_timezone())
        expires_in_days = attrs.get("expires_in_days")
        if expires_in_days is not None:
            attrs["expires_at"] = timezone.now() + timedelta(days=expires_in_days)
        return attrs


class FormLinkSerializer(serializers.ModelSerializer):
    client_name = serializers.SerializerMethodField()
    template = serializers.SerializerMethodField()
    template_name = serializers.SerializerMethodField()
    version_number = serializers.SerializerMethodField()
    created_by_email = serializers.SerializerMethodField()

    class Meta:
        model = FormLink
        fields = [
            "id",
            "client",
            "client_name",
            "template",
            "template_name",
            "template_version",
            "version_number",
            "status",
            "expires_at",
            "revoked_at",
            "max_submissions",
            "submission_count",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_client_name(self, obj: FormLink) -> str | None:
        return obj.client.display_name if obj.client else None

    def get_template(self, obj: FormLink) -> str:
        return str(obj.template_version.template_id)

    def get_template_name(self, obj: FormLink) -> str:
        return obj.template_version.template.name

    def get_version_number(self, obj: FormLink) -> int:
        return obj.template_version.version_number

    def get_created_by_email(self, obj: FormLink) -> str | None:
        return obj.created_by.email if obj.created_by else None


class FormLinkCreatedSerializer(FormLinkSerializer):
    token = serializers.SerializerMethodField()
    url = serializers.SerializerMethodField()

    class Meta(FormLinkSerializer.Meta):
        fields = [*FormLinkSerializer.Meta.fields, "token", "url"]
        read_only_fields = fields

    def get_token(self, obj: FormLink) -> str:
        return self.context.get("raw_token", "")

    def get_url(self, obj: FormLink) -> str:
        raw_token = self.context.get("raw_token", "")
        return build_form_url(raw_token) if raw_token else ""
