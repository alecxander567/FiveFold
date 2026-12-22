"""Member and profile response serializers."""

from rest_framework import serializers

from apps.accounts.models import MemberProfile, User


class MemberProfileSerializer(serializers.ModelSerializer):
    """Full profile visible to the owner and admins."""

    class Meta:
        model = MemberProfile
        fields = [
            "id",
            "display_name",
            "phone",
            "job_title",
            "bio",
            "approval_status",
            "availability_status",
            "joined_on",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class TeamMemberProfileSerializer(serializers.ModelSerializer):
    """Profile fields visible to other team members (phone excluded)."""

    class Meta:
        model = MemberProfile
        fields = [
            "id",
            "display_name",
            "job_title",
            "bio",
            "approval_status",
            "availability_status",
            "joined_on",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class UserSerializer(serializers.ModelSerializer):
    """Current-user representation with full own profile."""

    profile = serializers.SerializerMethodField()
    full_name = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "is_active",
            "date_joined",
            "profile",
        ]
        read_only_fields = fields

    def get_profile(self, obj: User):
        profile = getattr(obj, "profile", None)
        if profile is None:
            return None
        return MemberProfileSerializer(profile).data


class TeamMemberSerializer(serializers.ModelSerializer):
    """Team directory representation (phone excluded)."""

    profile = serializers.SerializerMethodField()
    full_name = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "date_joined",
            "profile",
        ]
        read_only_fields = fields

    def get_profile(self, obj: User):
        profile = getattr(obj, "profile", None)
        if profile is None:
            return None
        return TeamMemberProfileSerializer(profile).data


class MemberBriefSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "role"]
        read_only_fields = fields
