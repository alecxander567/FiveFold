from django.contrib import admin

from apps.tasks.models import Task, TaskComment, TaskCompletion


class TaskCommentInline(admin.TabularInline):
    model = TaskComment
    extra = 0


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "project",
        "status",
        "priority",
        "assignee",
        "due_date",
        "created_at",
    )
    list_filter = ("status", "priority")
    search_fields = ("title", "description", "project__name")
    inlines = [TaskCommentInline]


@admin.register(TaskComment)
class TaskCommentAdmin(admin.ModelAdmin):
    list_display = ("task", "author", "created_at")
    search_fields = ("task__title", "author__email")


@admin.register(TaskCompletion)
class TaskCompletionAdmin(admin.ModelAdmin):
    list_display = ("task", "submitted_by", "status", "reviewed_by", "reviewed_at")
    list_filter = ("status",)
    search_fields = ("task__title", "submitted_by__email")
