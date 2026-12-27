"""Member showcase serializers."""

from rest_framework import serializers

from apps.accounts.models import User
from apps.portfolio.models import MemberShowcase


class MemberShowcaseSerializer(serializers.ModelSerializer):
    user_email = serializers.SerializerMethodField()
    submitted_by_email = serializers.SerializerMethodField()
    reviewed_by_email = serializers.SerializerMethodField()

    class Meta:
        model = MemberShowcase
        fields = [
            "id",
            "user",
            "user_email",
            "public_name",
            "public_title",
            "public_bio",
            "skills",
            "portfolio_url",
            "status",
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

    def get_user_email(self, obj: MemberShowcase) -> str:
        return obj.user.email

    def get_submitted_by_email(self, obj: MemberShowcase) -> str | None:
        return obj.submitted_by.email if obj.submitted_by else None

    def get_reviewed_by_email(self, obj: MemberShowcase) -> str | None:
        return obj.reviewed_by.email if obj.reviewed_by else None


class MemberShowcaseCreateSerializer(serializers.Serializer):
    user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
    )
    public_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    public_title = serializers.CharField(max_length=150, required=False, allow_blank=True)
    public_bio = serializers.CharField(required=False, allow_blank=True)
    skills = serializers.ListField(
        child=serializers.CharField(max_length=40, allow_blank=True),
        required=False,
    )
    portfolio_url = serializers.URLField(required=False, allow_blank=True)


class MemberShowcaseUpdateSerializer(serializers.Serializer):
    public_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    public_title = serializers.CharField(max_length=150, required=False, allow_blank=True)
    public_bio = serializers.CharField(required=False, allow_blank=True)
    skills = serializers.ListField(
        child=serializers.CharField(max_length=40, allow_blank=True),
        required=False,
    )
    portfolio_url = serializers.URLField(required=False, allow_blank=True)
