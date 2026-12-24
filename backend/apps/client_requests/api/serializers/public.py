"""Public request-form serializers.

Public payloads use allowlisted fields only. They never expose internal IDs,
client notes, review notes, or admin data.
"""

from rest_framework import serializers

from apps.client_requests.models import Question, TemplateVersion


class PublicQuestionSerializer(serializers.ModelSerializer):
    options = serializers.SerializerMethodField()
    validation = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = [
            "key",
            "label",
            "help_text",
            "question_type",
            "is_required",
            "position",
            "options",
            "validation",
        ]
        read_only_fields = fields

    def get_options(self, obj: Question) -> list[dict]:
        options = []
        for option in obj.options_json or []:
            if not isinstance(option, dict):
                continue
            options.append(
                {
                    "value": str(option.get("value", "")),
                    "label": str(option.get("label", "")),
                    "description": str(option.get("description") or ""),
                }
            )
        return options

    def get_validation(self, obj: Question) -> dict:
        raw = obj.validation_json or {}
        safe: dict = {}
        if isinstance(raw.get("max_length"), int):
            safe["max_length"] = raw["max_length"]
        if raw.get("format") == "date":
            safe["format"] = "date"
        return safe


class PublicFormSerializer(serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    questions = PublicQuestionSerializer(many=True, read_only=True)

    class Meta:
        model = TemplateVersion
        fields = ["title", "description", "questions"]
        read_only_fields = fields

    def get_title(self, obj: TemplateVersion) -> str:
        return obj.template.name

    def get_description(self, obj: TemplateVersion) -> str:
        return obj.template.description


class PublicLinkFormSerializer(PublicFormSerializer):
    expires_at = serializers.SerializerMethodField()
    prepared_for = serializers.SerializerMethodField()

    class Meta(PublicFormSerializer.Meta):
        fields = [*PublicFormSerializer.Meta.fields, "expires_at", "prepared_for"]
        read_only_fields = fields

    def get_expires_at(self, obj: TemplateVersion):
        link = self.context.get("link")
        return link.expires_at if link is not None else None

    def get_prepared_for(self, obj: TemplateVersion) -> str:
        link = self.context.get("link")
        if link is None or link.client is None:
            return ""
        return link.client.display_name


class PublicSubmissionResponseSerializer(serializers.Serializer):
    status = serializers.CharField()
    message = serializers.CharField()


class PublicSubmissionSerializer(serializers.Serializer):
    submitted_name = serializers.CharField(max_length=200)
    submitted_email = serializers.EmailField(max_length=254)
    submitted_phone = serializers.CharField(
        max_length=30,
        required=False,
        allow_blank=True,
        default="",
    )
    answers = serializers.JSONField(required=False, default=dict)

    def validate_submitted_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Your name is required.")
        return value

    def validate_answers(self, value):
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError(
                "Answers must be a JSON object keyed by question key."
            )
        return value
