"""Client contact serializers."""

from rest_framework import serializers

from apps.clients.models import ClientContact


class ClientContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClientContact
        fields = [
            "id",
            "name",
            "role",
            "email",
            "phone",
            "is_primary",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ClientContactWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClientContact
        fields = ["name", "role", "email", "phone", "is_primary"]

    def validate_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Contact name is required.")
        return value
