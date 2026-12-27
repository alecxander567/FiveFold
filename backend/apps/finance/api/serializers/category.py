"""Expense category serializers."""

from rest_framework import serializers

from apps.finance.models import ExpenseCategory


class ExpenseCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpenseCategory
        fields = [
            "id",
            "name",
            "code",
            "is_active",
            "is_recurring",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ExpenseCategoryWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    code = serializers.CharField(max_length=50)
    is_active = serializers.BooleanField(required=False, default=True)
    is_recurring = serializers.BooleanField(required=False, default=False)


class ExpenseCategoryUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120, required=False)
    is_active = serializers.BooleanField(required=False)
    is_recurring = serializers.BooleanField(required=False)
