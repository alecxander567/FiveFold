"""Project budget serializers."""

from decimal import Decimal

from rest_framework import serializers

from apps.finance.models import BudgetRevision, ProjectBudget


class BudgetRevisionSerializer(serializers.ModelSerializer):
    created_by_email = serializers.SerializerMethodField()

    class Meta:
        model = BudgetRevision
        fields = [
            "id",
            "revision_number",
            "previous_amount",
            "new_amount",
            "currency",
            "notes",
            "created_by",
            "created_by_email",
            "created_at",
        ]
        read_only_fields = fields

    def get_created_by_email(self, obj: BudgetRevision) -> str | None:
        return obj.created_by.email if obj.created_by else None


class BudgetSerializer(serializers.ModelSerializer):
    project_name = serializers.SerializerMethodField()
    approved_by_email = serializers.SerializerMethodField()
    revisions = serializers.SerializerMethodField()

    class Meta:
        model = ProjectBudget
        fields = [
            "id",
            "project",
            "project_name",
            "approved_amount",
            "currency",
            "notes",
            "approved_by",
            "approved_by_email",
            "approved_at",
            "created_at",
            "updated_at",
            "revisions",
        ]
        read_only_fields = fields

    def get_project_name(self, obj: ProjectBudget) -> str:
        return obj.project.name

    def get_approved_by_email(self, obj: ProjectBudget) -> str | None:
        return obj.approved_by.email if obj.approved_by else None

    def get_revisions(self, obj: ProjectBudget) -> list[dict]:
        revisions = list(obj.revisions.all())
        return BudgetRevisionSerializer(revisions, many=True).data


class BudgetWriteSerializer(serializers.Serializer):
    approved_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    currency = serializers.CharField(max_length=3, required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
