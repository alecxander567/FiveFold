"""Member administration serializers."""

from rest_framework import serializers

from apps.accounts.models import User


class MemberRejectSerializer(serializers.Serializer):
    review_notes = serializers.CharField(required=False, allow_blank=True)


class RoleChangeSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=User.Role.choices)
