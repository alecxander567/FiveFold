"""Expense serializers."""

from decimal import Decimal

from rest_framework import serializers

from apps.finance.models import Expense, ExpenseCategory
from apps.projects.models import Project


class ExpenseSerializer(serializers.ModelSerializer):
    project_name = serializers.SerializerMethodField()
    category_name = serializers.SerializerMethodField()
    recorded_by_email = serializers.SerializerMethodField()
    reviewed_by_email = serializers.SerializerMethodField()

    class Meta:
        model = Expense
        fields = [
            "id",
            "project",
            "project_name",
            "category",
            "category_name",
            "description",
            "amount",
            "currency",
            "incurred_on",
            "vendor",
            "reference",
            "status",
            "recorded_by",
            "recorded_by_email",
            "reviewed_by",
            "reviewed_by_email",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_project_name(self, obj: Expense) -> str | None:
        return obj.project.name if obj.project else None

    def get_category_name(self, obj: Expense) -> str:
        return obj.category.name

    def get_recorded_by_email(self, obj: Expense) -> str | None:
        return obj.recorded_by.email if obj.recorded_by else None

    def get_reviewed_by_email(self, obj: Expense) -> str | None:
        return obj.reviewed_by.email if obj.reviewed_by else None


class ExpenseWriteSerializer(serializers.Serializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.all(),
        required=False,
        allow_null=True,
    )
    category = serializers.PrimaryKeyRelatedField(queryset=ExpenseCategory.objects.all())
    description = serializers.CharField()
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    currency = serializers.CharField(max_length=3, required=False, allow_blank=True)
    incurred_on = serializers.DateField(required=False, allow_null=True)
    vendor = serializers.CharField(max_length=200, required=False, allow_blank=True)
    reference = serializers.CharField(max_length=120, required=False, allow_blank=True)


class ExpenseUpdateSerializer(serializers.Serializer):
    category = serializers.PrimaryKeyRelatedField(
        queryset=ExpenseCategory.objects.all(),
        required=False,
    )
    description = serializers.CharField(required=False)
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
    )
    currency = serializers.CharField(max_length=3, required=False, allow_blank=True)
    incurred_on = serializers.DateField(required=False, allow_null=True)
    vendor = serializers.CharField(max_length=200, required=False, allow_blank=True)
    reference = serializers.CharField(max_length=120, required=False, allow_blank=True)
