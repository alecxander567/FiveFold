"""Client request/response serializers."""

from rest_framework import serializers

from apps.clients.models import Client, ClientContact


class ClientContactSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = ClientContact
        fields = ["id", "name", "role", "email", "phone", "is_primary"]
        read_only_fields = fields


class ClientListSerializer(serializers.ModelSerializer):
    contact_count = serializers.SerializerMethodField()
    created_by_email = serializers.SerializerMethodField()

    class Meta:
        model = Client
        fields = [
            "id",
            "client_type",
            "name",
            "organization_name",
            "primary_email",
            "primary_phone",
            "industry",
            "service_type",
            "status",
            "contact_count",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_contact_count(self, obj: Client) -> int:
        annotated = getattr(obj, "contact_count", None)
        if annotated is not None:
            return annotated
        return obj.contacts.count()

    def get_created_by_email(self, obj: Client) -> str | None:
        return obj.created_by.email if obj.created_by else None


class ClientDetailSerializer(ClientListSerializer):
    contacts = ClientContactSummarySerializer(many=True, read_only=True)

    class Meta(ClientListSerializer.Meta):
        fields = [
            *ClientListSerializer.Meta.fields,
            "website",
            "contacts",
        ]
        read_only_fields = fields


class ClientWriteSerializer(serializers.ModelSerializer):
    confirm_duplicate = serializers.BooleanField(
        write_only=True,
        required=False,
        default=False,
        help_text="Set to true to save even when a matching email or phone exists.",
    )

    class Meta:
        model = Client
        fields = [
            "client_type",
            "name",
            "organization_name",
            "primary_email",
            "primary_phone",
            "website",
            "industry",
            "service_type",
            "status",
            "confirm_duplicate",
        ]

    def validate_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Client name is required.")
        return value


class ClientDuplicateQuerySerializer(serializers.Serializer):
    """Query parameters for the read-only duplicate check."""

    email = serializers.EmailField(required=False, allow_blank=True)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=30)
    exclude = serializers.UUIDField(required=False)
