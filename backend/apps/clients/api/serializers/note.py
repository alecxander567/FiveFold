"""Private internal note serializers."""

from rest_framework import serializers

from apps.clients.models import ClientNote


class ClientNoteSerializer(serializers.ModelSerializer):
    author_email = serializers.SerializerMethodField()

    class Meta:
        model = ClientNote
        fields = ["id", "body", "visibility", "author_email", "created_at", "updated_at"]
        read_only_fields = fields

    def get_author_email(self, obj: ClientNote) -> str | None:
        return obj.author.email if obj.author else None


class ClientNoteWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClientNote
        fields = ["body"]

    def validate_body(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Note body is required.")
        return value
