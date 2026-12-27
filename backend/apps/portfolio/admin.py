from django.contrib import admin

from apps.portfolio.models import MemberShowcase, ProjectShowcase


@admin.register(ProjectShowcase)
class ProjectShowcaseAdmin(admin.ModelAdmin):
    list_display = (
        "public_title",
        "project",
        "status",
        "client_identifying_content",
        "client_consent_recorded",
        "published_at",
    )
    list_filter = ("status", "client_identifying_content", "client_consent_recorded")
    search_fields = ("public_title", "public_summary", "project__name")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(MemberShowcase)
class MemberShowcaseAdmin(admin.ModelAdmin):
    list_display = ("public_name", "public_title", "user", "status", "published_at")
    list_filter = ("status",)
    search_fields = ("public_name", "public_title", "user__email")
    readonly_fields = ("id", "created_at", "updated_at")
