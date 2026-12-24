"""Project, membership, milestone, activity, and conversion serializers."""

from rest_framework import serializers

from apps.accounts.models import User
from apps.clients.models import Client
from apps.projects.models import Milestone, Project, ProjectActivity, ProjectMember


class ProjectMemberSerializer(serializers.ModelSerializer):
    user_email = serializers.SerializerMethodField()
    user_full_name = serializers.SerializerMethodField()

    class Meta:
        model = ProjectMember
        fields = [
            "id",
            "user",
            "user_email",
            "user_full_name",
            "project_role",
            "joined_at",
            "left_at",
        ]
        read_only_fields = fields

    def get_user_email(self, obj: ProjectMember) -> str:
        return obj.user.email

    def get_user_full_name(self, obj: ProjectMember) -> str:
        return obj.user.get_full_name()


class MilestoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = Milestone
        fields = [
            "id",
            "title",
            "description",
            "due_date",
            "status",
            "position",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ProjectListSerializer(serializers.ModelSerializer):
    client_name = serializers.SerializerMethodField()
    project_lead_email = serializers.SerializerMethodField()
    created_by_email = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id",
            "client",
            "client_name",
            "name",
            "summary",
            "status",
            "priority",
            "start_date",
            "target_end_date",
            "project_lead",
            "project_lead_email",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_client_name(self, obj: Project) -> str:
        return obj.client.display_name

    def get_project_lead_email(self, obj: Project) -> str | None:
        return obj.project_lead.email if obj.project_lead else None

    def get_created_by_email(self, obj: Project) -> str | None:
        return obj.created_by.email if obj.created_by else None


class ProjectDetailSerializer(ProjectListSerializer):
    source_submission = serializers.SerializerMethodField()
    members = serializers.SerializerMethodField()
    milestones = serializers.SerializerMethodField()

    class Meta(ProjectListSerializer.Meta):
        fields = [
            *ProjectListSerializer.Meta.fields,
            "description",
            "actual_start_at",
            "completed_at",
            "source_submission",
            "members",
            "milestones",
        ]
        read_only_fields = fields

    def get_source_submission(self, obj: Project) -> str | None:
        return str(obj.source_submission_id) if obj.source_submission_id else None

    def get_members(self, obj: Project) -> list[dict]:
        members = list(obj.members.all())
        return ProjectMemberSerializer(members, many=True).data

    def get_milestones(self, obj: Project) -> list[dict]:
        milestones = list(obj.milestones.all())
        return MilestoneSerializer(milestones, many=True).data


class ProjectWriteSerializer(serializers.Serializer):
    client = serializers.PrimaryKeyRelatedField(queryset=Client.objects.all())
    name = serializers.CharField(max_length=200, required=False)
    summary = serializers.CharField(max_length=255, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(choices=Project.Status.choices, required=False)
    priority = serializers.ChoiceField(choices=Project.Priority.choices, required=False)
    start_date = serializers.DateField(required=False, allow_null=True)
    target_end_date = serializers.DateField(required=False, allow_null=True)
    project_lead = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
    )

    def validate_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Project name is required.")
        return value


class ProjectStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Project.Status.choices)


class ProjectMemberWriteSerializer(serializers.Serializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    project_role = serializers.CharField(
        max_length=50,
        required=False,
        allow_blank=True,
        default="member",
    )


class MilestoneWriteSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    due_date = serializers.DateField(required=False, allow_null=True)
    status = serializers.ChoiceField(choices=Milestone.Status.choices, required=False)
    position = serializers.IntegerField(required=False, min_value=0)

    def validate_title(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Milestone title is required.")
        return value


class ProjectActivitySerializer(serializers.ModelSerializer):
    actor_email = serializers.SerializerMethodField()

    class Meta:
        model = ProjectActivity
        fields = ["id", "action", "summary", "metadata", "actor_email", "created_at"]
        read_only_fields = fields

    def get_actor_email(self, obj: ProjectActivity) -> str | None:
        return obj.actor.email if obj.actor else None


class SubmissionConvertSerializer(serializers.Serializer):
    """Optional overrides when converting an accepted submission."""

    name = serializers.CharField(max_length=200, required=False)
    summary = serializers.CharField(max_length=255, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(
        choices=[Project.Status.DRAFT, Project.Status.PLANNING],
        required=False,
    )
    priority = serializers.ChoiceField(choices=Project.Priority.choices, required=False)
    start_date = serializers.DateField(required=False, allow_null=True)
    target_end_date = serializers.DateField(required=False, allow_null=True)
    project_lead = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
    )

    def validate_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Project name is required.")
        return value
