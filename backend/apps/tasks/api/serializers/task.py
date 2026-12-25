"""Task, completion, and comment serializers."""

from rest_framework import serializers

from apps.accounts.models import User
from apps.projects.models import Project
from apps.tasks.models import Task, TaskComment, TaskCompletion


def _user_name(user: User | None) -> str | None:
    """Return a display name for a user without falling back to the email."""
    if user is None:
        return None
    name = user.get_full_name().strip()
    if name and name != user.email:
        return name
    profile = getattr(user, "profile", None)
    display_name = (getattr(profile, "display_name", "") or "").strip()
    return display_name or None


class TaskCompletionSerializer(serializers.ModelSerializer):
    submitted_by_email = serializers.SerializerMethodField()
    submitted_by_name = serializers.SerializerMethodField()
    reviewed_by_email = serializers.SerializerMethodField()
    reviewed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = TaskCompletion
        fields = [
            "id",
            "documentation",
            "status",
            "submitted_by",
            "submitted_by_email",
            "submitted_by_name",
            "reviewed_by",
            "reviewed_by_email",
            "reviewed_by_name",
            "reviewed_at",
            "review_notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_submitted_by_email(self, obj: TaskCompletion) -> str | None:
        return obj.submitted_by.email if obj.submitted_by else None

    def get_submitted_by_name(self, obj: TaskCompletion) -> str | None:
        return _user_name(obj.submitted_by)

    def get_reviewed_by_email(self, obj: TaskCompletion) -> str | None:
        return obj.reviewed_by.email if obj.reviewed_by else None

    def get_reviewed_by_name(self, obj: TaskCompletion) -> str | None:
        return _user_name(obj.reviewed_by)


class TaskCommentSerializer(serializers.ModelSerializer):
    author_email = serializers.SerializerMethodField()
    author_name = serializers.SerializerMethodField()

    class Meta:
        model = TaskComment
        fields = [
            "id",
            "author",
            "author_email",
            "author_name",
            "body",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_author_email(self, obj: TaskComment) -> str | None:
        return obj.author.email if obj.author else None

    def get_author_name(self, obj: TaskComment) -> str | None:
        return _user_name(obj.author)


class TaskListSerializer(serializers.ModelSerializer):
    project_name = serializers.SerializerMethodField()
    project_status = serializers.SerializerMethodField()
    assignee_email = serializers.SerializerMethodField()
    assignee_name = serializers.SerializerMethodField()
    created_by_email = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "id",
            "project",
            "project_name",
            "project_status",
            "title",
            "status",
            "priority",
            "assignee",
            "assignee_email",
            "assignee_name",
            "created_by_email",
            "created_by_name",
            "start_date",
            "due_date",
            "completed_at",
            "position",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_project_name(self, obj: Task) -> str:
        return obj.project.name

    def get_project_status(self, obj: Task) -> str:
        return obj.project.status

    def get_assignee_email(self, obj: Task) -> str | None:
        return obj.assignee.email if obj.assignee else None

    def get_assignee_name(self, obj: Task) -> str | None:
        return _user_name(obj.assignee)

    def get_created_by_email(self, obj: Task) -> str | None:
        return obj.created_by.email if obj.created_by else None

    def get_created_by_name(self, obj: Task) -> str | None:
        return _user_name(obj.created_by)


class TaskDetailSerializer(TaskListSerializer):
    completions = serializers.SerializerMethodField()
    comments = serializers.SerializerMethodField()

    class Meta(TaskListSerializer.Meta):
        fields = [
            *TaskListSerializer.Meta.fields,
            "description",
            "completions",
            "comments",
        ]
        read_only_fields = fields

    def get_completions(self, obj: Task) -> list[dict]:
        return TaskCompletionSerializer(list(obj.completions.all()), many=True).data

    def get_comments(self, obj: Task) -> list[dict]:
        return TaskCommentSerializer(list(obj.comments.all()), many=True).data


class TaskCreateSerializer(serializers.Serializer):
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all())
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(
        choices=[Task.Status.BACKLOG, Task.Status.TODO],
        required=False,
    )
    priority = serializers.ChoiceField(choices=Task.Priority.choices, required=False)
    assignee = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
    )
    start_date = serializers.DateField(required=False, allow_null=True)
    due_date = serializers.DateField(required=False, allow_null=True)
    position = serializers.IntegerField(required=False, min_value=0)

    def validate_title(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Task title is required.")
        return value


class TaskBulkItemSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True)
    due_date = serializers.DateField(required=False, allow_null=True)

    def validate_title(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Task title is required.")
        return value


class TaskBulkCreateSerializer(serializers.Serializer):
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all())
    assignee = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
    )
    status = serializers.ChoiceField(
        choices=[Task.Status.BACKLOG, Task.Status.TODO],
        required=False,
    )
    priority = serializers.ChoiceField(choices=Task.Priority.choices, required=False)
    start_date = serializers.DateField(required=False, allow_null=True)
    due_date = serializers.DateField(required=False, allow_null=True)
    items = TaskBulkItemSerializer(many=True)

    def validate_items(self, value: list[dict]) -> list[dict]:
        if not value:
            raise serializers.ValidationError("Add at least one task to the list.")
        if len(value) > 50:
            raise serializers.ValidationError("A task list can contain at most 50 tasks.")
        return value


class TaskUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    priority = serializers.ChoiceField(choices=Task.Priority.choices, required=False)
    assignee = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
    )
    start_date = serializers.DateField(required=False, allow_null=True)
    due_date = serializers.DateField(required=False, allow_null=True)
    position = serializers.IntegerField(required=False, min_value=0)

    def validate_title(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Task title is required.")
        return value


class TaskStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Task.Status.choices)


class TaskAssignSerializer(serializers.Serializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())


class TaskCompletionSubmitSerializer(serializers.Serializer):
    documentation = serializers.CharField()

    def validate_documentation(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Completion documentation is required.")
        return value


class TaskCompletionDeclineSerializer(serializers.Serializer):
    review_notes = serializers.CharField(required=False, allow_blank=True)

    def validate_review_notes(self, value: str) -> str:
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError(
                "Review notes are required when declining completion documentation."
            )
        return value


class TaskCommentWriteSerializer(serializers.Serializer):
    body = serializers.CharField()

    def validate_body(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Comment body is required.")
        return value
