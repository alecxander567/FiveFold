"""Member allocation serializers."""

from decimal import Decimal

from rest_framework import serializers

from apps.accounts.models import User
from apps.finance.models import MemberAllocation
from apps.projects.models import Project


def _user_name(user: User | None) -> str | None:
    if user is None:
        return None
    name = user.get_full_name().strip()
    if name and name != user.email:
        return name
    profile = getattr(user, "profile", None)
    display_name = (getattr(profile, "display_name", "") or "").strip()
    return display_name or None


class AllocationSerializer(serializers.ModelSerializer):
    project_name = serializers.SerializerMethodField()
    user_email = serializers.SerializerMethodField()
    user_name = serializers.SerializerMethodField()
    created_by_email = serializers.SerializerMethodField()
    approved_by_email = serializers.SerializerMethodField()
    exception_approved_by_email = serializers.SerializerMethodField()

    class Meta:
        model = MemberAllocation
        fields = [
            "id",
            "project",
            "project_name",
            "user",
            "user_email",
            "user_name",
            "basis",
            "basis_value",
            "allocated_amount",
            "currency",
            "description",
            "status",
            "approved_by",
            "approved_by_email",
            "approved_at",
            "exception_approved",
            "exception_reason",
            "exception_approved_by",
            "exception_approved_by_email",
            "exception_approved_at",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_project_name(self, obj: MemberAllocation) -> str:
        return obj.project.name

    def get_user_email(self, obj: MemberAllocation) -> str:
        return obj.user.email

    def get_user_name(self, obj: MemberAllocation) -> str | None:
        return _user_name(obj.user)

    def get_created_by_email(self, obj: MemberAllocation) -> str | None:
        return obj.created_by.email if obj.created_by else None

    def get_approved_by_email(self, obj: MemberAllocation) -> str | None:
        return obj.approved_by.email if obj.approved_by else None

    def get_exception_approved_by_email(self, obj: MemberAllocation) -> str | None:
        return obj.exception_approved_by.email if obj.exception_approved_by else None


class AllocationCreateSerializer(serializers.Serializer):
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all())
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    basis = serializers.ChoiceField(choices=MemberAllocation.Basis.choices)
    basis_value = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        required=False,
        allow_null=True,
    )
    allocated_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    currency = serializers.CharField(max_length=3, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)


class AllocationUpdateSerializer(serializers.Serializer):
    basis = serializers.ChoiceField(choices=MemberAllocation.Basis.choices, required=False)
    basis_value = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        required=False,
        allow_null=True,
    )
    allocated_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
    )
    description = serializers.CharField(required=False, allow_blank=True)


class AllocationApproveSerializer(serializers.Serializer):
    allow_over_allocation = serializers.BooleanField(required=False, default=False)
    exception_reason = serializers.CharField(required=False, allow_blank=True)
