from django.contrib import admin

from apps.client_requests.models import (
    Answer,
    FormLink,
    Question,
    RequestTemplate,
    Submission,
    TemplateVersion,
)


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 0
    readonly_fields = ("key", "label", "question_type", "is_required", "position")


@admin.register(RequestTemplate)
class RequestTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "is_default", "created_at")
    list_filter = ("is_active", "is_default")
    search_fields = ("name",)


@admin.register(TemplateVersion)
class TemplateVersionAdmin(admin.ModelAdmin):
    list_display = ("template", "version_number", "published_at", "created_at")
    inlines = [QuestionInline]


@admin.register(FormLink)
class FormLinkAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "client",
        "template_version",
        "status",
        "submission_count",
        "max_submissions",
        "expires_at",
    )
    list_filter = ("status",)
    readonly_fields = ("token_hash", "created_at", "updated_at")


class AnswerInline(admin.TabularInline):
    model = Answer
    extra = 0
    readonly_fields = ("question_key", "question_label", "answer_json")


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("submitted_name", "submitted_email", "status", "submitted_at", "client")
    list_filter = ("status",)
    search_fields = ("submitted_name", "submitted_email")
    inlines = [AnswerInline]
