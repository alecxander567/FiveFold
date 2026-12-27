"""Public portfolio serializers. Fields are an explicit allowlist."""

from rest_framework import serializers

from apps.portfolio.models import MemberShowcase, ProjectShowcase


class PublicProjectShowcaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectShowcase
        fields = [
            "id",
            "public_title",
            "public_summary",
            "challenge",
            "solution",
            "technology_tags",
            "cover_image_key",
            "public_url",
            "published_at",
        ]
        read_only_fields = fields


class PublicMemberShowcaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = MemberShowcase
        fields = [
            "id",
            "public_name",
            "public_title",
            "public_bio",
            "skills",
            "portfolio_url",
            "published_at",
        ]
        read_only_fields = fields
