from django.contrib import admin

from apps.projects.models import Milestone, Project, ProjectActivity, ProjectMember


class ProjectMemberInline(admin.TabularInline):
    model = ProjectMember
    extra = 0


class MilestoneInline(admin.TabularInline):
    model = Milestone
    extra = 0


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "client", "status", "priority", "project_lead", "created_at")
    list_filter = ("status", "priority")
    search_fields = ("name", "summary", "client__name")
    inlines = [ProjectMemberInline, MilestoneInline]


@admin.register(ProjectActivity)
class ProjectActivityAdmin(admin.ModelAdmin):
    list_display = ("project", "action", "actor", "created_at")
    list_filter = ("action",)
    readonly_fields = ("project", "actor", "action", "summary", "metadata", "created_at")
