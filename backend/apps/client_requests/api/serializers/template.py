"""Template, version, and question serializers."""

from rest_framework import serializers

from apps.client_requests.models import Question, RequestTemplate, TemplateVersion

QUESTION_KEY_PATTERN = r"^[a-z][a-z0-9_]*$"
MAX_TEXT_LENGTH_LIMIT = 5000


class QuestionInputSerializer(serializers.Serializer):
    key = serializers.RegexField(
        QUESTION_KEY_PATTERN,
        max_length=64,
        error_messages={
            "invalid": "Use lowercase letters, numbers, and underscores; start with a letter."
        },
    )
    label = serializers.CharField(max_length=255)
    help_text = serializers.CharField(required=False, allow_blank=True, default="")
    question_type = serializers.ChoiceField(choices=Question.QuestionType.choices)
    is_required = serializers.BooleanField(required=False, default=False)
    position = serializers.IntegerField(required=False, min_value=1)
    options = serializers.JSONField(required=False, default=list)
    validation = serializers.JSONField(required=False, default=dict)

    def validate_label(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Question label is required.")
        return value

    def validate(self, attrs: dict) -> dict:
        question_type = attrs["question_type"]
        options = attrs.get("options") or []
        validation = attrs.get("validation") or {}

        if question_type in Question.CHOICE_TYPES:
            if not isinstance(options, list) or not options:
                raise serializers.ValidationError(
                    {"options": "Choice questions need at least one option."}
                )
            cleaned_options = []
            seen_values: set[str] = set()
            for option in options:
                if not isinstance(option, dict):
                    raise serializers.ValidationError(
                        {"options": "Each option must be an object with value and label."}
                    )
                option_value = str(option.get("value", "")).strip()
                option_label = str(option.get("label", "")).strip()
                description = str(option.get("description") or "")
                if not option_value or not option_label:
                    raise serializers.ValidationError(
                        {"options": "Each option needs a non-empty value and label."}
                    )
                if option_value in seen_values:
                    raise serializers.ValidationError(
                        {"options": f"Duplicate option value: {option_value}."}
                    )
                seen_values.add(option_value)
                cleaned_options.append(
                    {
                        "value": option_value,
                        "label": option_label,
                        "description": description,
                    }
                )
            attrs["options_json"] = cleaned_options
        else:
            if options:
                raise serializers.ValidationError(
                    {"options": "Only choice questions can define options."}
                )
            attrs["options_json"] = []

        if not isinstance(validation, dict):
            raise serializers.ValidationError({"validation": "Validation rules must be an object."})
        unknown_rules = set(validation) - {"max_length", "format"}
        if unknown_rules:
            rule_names = ", ".join(sorted(unknown_rules))
            raise serializers.ValidationError(
                {"validation": f"Unsupported validation rule(s): {rule_names}."}
            )
        cleaned_validation: dict = {}
        if "max_length" in validation:
            max_length = validation["max_length"]
            if (
                not isinstance(max_length, int)
                or isinstance(max_length, bool)
                or max_length < 1
                or max_length > MAX_TEXT_LENGTH_LIMIT
            ):
                raise serializers.ValidationError(
                    {"validation": "max_length must be between 1 and 5000."}
                )
            cleaned_validation["max_length"] = max_length
        if "format" in validation:
            if validation["format"] != "date" or question_type != Question.QuestionType.SHORT_TEXT:
                raise serializers.ValidationError(
                    {"validation": "format 'date' is only allowed for short text questions."}
                )
            cleaned_validation["format"] = "date"
        attrs["validation_json"] = cleaned_validation

        attrs.pop("options", None)
        attrs.pop("validation", None)
        return attrs


class TemplateCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    is_active = serializers.BooleanField(required=False, default=True)
    is_default = serializers.BooleanField(required=False, default=False)
    questions = QuestionInputSerializer(many=True, required=False)

    def validate_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Template name is required.")
        return value


class TemplateUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)
    is_default = serializers.BooleanField(required=False)

    def validate_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Template name is required.")
        return value


class TemplateVersionCreateSerializer(serializers.Serializer):
    questions = QuestionInputSerializer(many=True, required=False)


class QuestionOutputSerializer(serializers.ModelSerializer):
    options = serializers.JSONField(source="options_json", read_only=True)
    validation = serializers.JSONField(source="validation_json", read_only=True)

    class Meta:
        model = Question
        fields = [
            "id",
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


class TemplateVersionSerializer(serializers.ModelSerializer):
    created_by_email = serializers.SerializerMethodField()
    questions = QuestionOutputSerializer(many=True, read_only=True)

    class Meta:
        model = TemplateVersion
        fields = [
            "id",
            "version_number",
            "published_at",
            "created_at",
            "created_by_email",
            "questions",
        ]
        read_only_fields = fields

    def get_created_by_email(self, obj: TemplateVersion) -> str | None:
        return obj.created_by.email if obj.created_by else None


class TemplateListSerializer(serializers.ModelSerializer):
    created_by_email = serializers.SerializerMethodField()
    latest_version_number = serializers.SerializerMethodField()
    versions_count = serializers.SerializerMethodField()

    class Meta:
        model = RequestTemplate
        fields = [
            "id",
            "name",
            "description",
            "is_active",
            "is_default",
            "created_by_email",
            "latest_version_number",
            "versions_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_created_by_email(self, obj: RequestTemplate) -> str | None:
        return obj.created_by.email if obj.created_by else None

    def _versions(self, obj: RequestTemplate) -> list:
        versions = list(obj.versions.all())
        return sorted(versions, key=lambda version: version.version_number, reverse=True)

    def get_latest_version_number(self, obj: RequestTemplate) -> int | None:
        versions = self._versions(obj)
        return versions[0].version_number if versions else None

    def get_versions_count(self, obj: RequestTemplate) -> int:
        return len(self._versions(obj))


class TemplateDetailSerializer(TemplateListSerializer):
    versions = serializers.SerializerMethodField()

    class Meta(TemplateListSerializer.Meta):
        fields = [*TemplateListSerializer.Meta.fields, "versions"]
        read_only_fields = fields

    def get_versions(self, obj: RequestTemplate) -> list[dict]:
        versions = self._versions(obj)
        return TemplateVersionSerializer(versions, many=True).data
