"""Invitation response serializers."""

from rest_framework import serializers

from apps.accounts.models import Invitation


class InvitationSerializer(serializers.ModelSerializer):
    invited_by_email = serializers.EmailField(source="invited_by.email", read_only=True)

    class Meta:
        model = Invitation
        fields = [
            "id",
            "email",
            "status",
            "expires_at",
            "accepted_by",
            "accepted_at",
            "revoked_at",
            "created_at",
            "updated_at",
            "invited_by",
            "invited_by_email",
        ]
        read_only_fields = fields


class InvitationCreatedSerializer(InvitationSerializer):
    """Invitation response that includes the raw token exactly once."""

    token = serializers.CharField(read_only=True)

    class Meta(InvitationSerializer.Meta):
        fields = [*InvitationSerializer.Meta.fields, "token"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["token"] = self.context.get("raw_token", "")
        return data


class InvitationPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invitation
        fields = ["email", "expires_at"]
        read_only_fields = fields
