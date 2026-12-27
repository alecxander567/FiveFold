"""Payment serializers."""

from decimal import Decimal

from rest_framework import serializers

from apps.clients.models import Client
from apps.finance.models import Payment
from apps.projects.models import Project


class PaymentSerializer(serializers.ModelSerializer):
    project_name = serializers.SerializerMethodField()
    client_name = serializers.SerializerMethodField()
    recorded_by_email = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "id",
            "project",
            "project_name",
            "client",
            "client_name",
            "amount",
            "currency",
            "received_on",
            "method",
            "reference",
            "status",
            "recorded_by",
            "recorded_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_project_name(self, obj: Payment) -> str:
        return obj.project.name

    def get_client_name(self, obj: Payment) -> str:
        return obj.client.display_name

    def get_recorded_by_email(self, obj: Payment) -> str | None:
        return obj.recorded_by.email if obj.recorded_by else None


class PaymentCreateSerializer(serializers.Serializer):
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all())
    client = serializers.PrimaryKeyRelatedField(
        queryset=Client.objects.all(),
        required=False,
        allow_null=True,
    )
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    currency = serializers.CharField(max_length=3, required=False, allow_blank=True)
    received_on = serializers.DateField(required=False, allow_null=True)
    method = serializers.CharField(max_length=60, required=False, allow_blank=True)
    reference = serializers.CharField(max_length=120, required=False, allow_blank=True)


class PaymentUpdateSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
    )
    currency = serializers.CharField(max_length=3, required=False, allow_blank=True)
    received_on = serializers.DateField(required=False, allow_null=True)
    method = serializers.CharField(max_length=60, required=False, allow_blank=True)
    reference = serializers.CharField(max_length=120, required=False, allow_blank=True)


class PaymentStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Payment.Status.choices)


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True)
