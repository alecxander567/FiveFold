"""Submission review input/output serializers (private)."""

from rest_framework import serializers

from apps.client_requests.models import Answer, Submission


class AnswerSerializer(serializers.ModelSerializer):
    question_type = serializers.SerializerMethodField()
    answer = serializers.JSONField(source="answer_json", read_only=True)

    class Meta:
        model = Answer
        fields = [
            "id",
            "question_key",
            "question_label",
            "question_type",
            "answer",
        ]
        read_only_fields = fields

    def get_question_type(self, obj: Answer) -> str | None:
        return obj.question.question_type if obj.question else None


class SubmissionListSerializer(serializers.ModelSerializer):
    source = serializers.SerializerMethodField()
    template_name = serializers.SerializerMethodField()
    version_number = serializers.SerializerMethodField()
    client_name = serializers.SerializerMethodField()
    converted_project = serializers.SerializerMethodField()
    reviewed_by_email = serializers.SerializerMethodField()

    class Meta:
        model = Submission
        fields = [
            "id",
            "submitted_name",
            "submitted_email",
            "submitted_phone",
            "status",
            "source",
            "template_name",
            "version_number",
            "client",
            "client_name",
            "converted_project",
            "reviewed_by_email",
            "reviewed_at",
            "review_notes",
            "submitted_at",
            "created_at",
        ]
        read_only_fields = fields

    def get_source(self, obj: Submission) -> str:
        return "website" if obj.form_link_id is None else "form_link"

    def get_template_name(self, obj: Submission) -> str:
        return obj.template_version.template.name

    def get_version_number(self, obj: Submission) -> int:
        return obj.template_version.version_number

    def get_client_name(self, obj: Submission) -> str | None:
        return obj.client.display_name if obj.client else None

    def get_converted_project(self, obj: Submission) -> str | None:
        project = getattr(obj, "converted_project", None)
        return str(project.id) if project is not None else None

    def get_reviewed_by_email(self, obj: Submission) -> str | None:
        return obj.reviewed_by.email if obj.reviewed_by else None


class SubmissionDetailSerializer(SubmissionListSerializer):
    answers = serializers.SerializerMethodField()

    class Meta(SubmissionListSerializer.Meta):
        fields = [*SubmissionListSerializer.Meta.fields, "answers"]
        read_only_fields = fields

    def get_answers(self, obj: Submission) -> list[dict]:
        answers = getattr(obj, "ordered_answers", None)
        if answers is None:
            answers = obj.answers.select_related("question").order_by(
                "question__position", "created_at"
            )
        return AnswerSerializer(answers, many=True).data


class SubmissionReviewNotesSerializer(serializers.Serializer):
    review_notes = serializers.CharField(required=False, allow_blank=True, max_length=4000)


class SubmissionClarifySerializer(serializers.Serializer):
    review_notes = serializers.CharField(max_length=4000)


class SubmissionDeclineSerializer(serializers.Serializer):
    review_notes = serializers.CharField(required=False, allow_blank=True, max_length=4000)


class SubmissionAcceptSerializer(serializers.Serializer):
    client_id = serializers.UUIDField(required=False, allow_null=True)
    confirm_duplicate = serializers.BooleanField(required=False, default=False)
    review_notes = serializers.CharField(required=False, allow_blank=True, max_length=4000)

    def validate(self, attrs: dict) -> dict:
        if "review_notes" in attrs and attrs["review_notes"] is not None:
            attrs["review_notes"] = attrs["review_notes"].strip()
        return attrs
