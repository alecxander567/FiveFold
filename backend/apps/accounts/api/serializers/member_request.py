"""Join request serializers."""

from rest_framework import serializers

from apps.accounts.api.serializers.user import MemberBriefSerializer
from apps.accounts.models import MemberRequest


class MemberRequestCreateSerializer(serializers.Serializer):
    message = serializers.CharField(required=False, allow_blank=True)
    portfolio_url = serializers.URLField(required=False, allow_blank=True)
    portfolio_file_key = serializers.CharField(max_length=255, required=False, allow_blank=True)
    resume_file_key = serializers.CharField(max_length=255, required=False, allow_blank=True)


class MemberRequestReviewSerializer(serializers.Serializer):
    review_notes = serializers.CharField(required=False, allow_blank=True)


class MemberRequestSerializer(serializers.ModelSerializer):
    user = MemberBriefSerializer(read_only=True)
    reviewed_by = MemberBriefSerializer(read_only=True, allow_null=True)

    class Meta:
        model = MemberRequest
        fields = [
            "id",
            "user",
            "message",
            "portfolio_url",
            "portfolio_file_key",
            "resume_file_key",
            "status",
            "reviewed_by",
            "reviewed_at",
            "review_notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
