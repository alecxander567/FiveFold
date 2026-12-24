"""API URLs for the projects domain (mounted under /api/v1/)."""

from django.urls import path

from apps.projects.api.views.projects import (
    MilestoneDetailView,
    MilestoneListCreateView,
    ProjectActivityListView,
    ProjectArchiveView,
    ProjectDetailView,
    ProjectListCreateView,
    ProjectMemberDetailView,
    ProjectMemberListCreateView,
    ProjectRestoreView,
    ProjectStatusView,
)

urlpatterns = [
    path("projects/", ProjectListCreateView.as_view(), name="project-list-create"),
    path("projects/<uuid:pk>/", ProjectDetailView.as_view(), name="project-detail"),
    path("projects/<uuid:pk>/status/", ProjectStatusView.as_view(), name="project-status"),
    path("projects/<uuid:pk>/archive/", ProjectArchiveView.as_view(), name="project-archive"),
    path("projects/<uuid:pk>/restore/", ProjectRestoreView.as_view(), name="project-restore"),
    path(
        "projects/<uuid:pk>/members/",
        ProjectMemberListCreateView.as_view(),
        name="project-member-list-create",
    ),
    path(
        "projects/<uuid:pk>/members/<uuid:user_pk>/",
        ProjectMemberDetailView.as_view(),
        name="project-member-detail",
    ),
    path(
        "projects/<uuid:pk>/milestones/",
        MilestoneListCreateView.as_view(),
        name="project-milestone-list-create",
    ),
    path(
        "projects/<uuid:pk>/milestones/<uuid:milestone_pk>/",
        MilestoneDetailView.as_view(),
        name="project-milestone-detail",
    ),
    path(
        "projects/<uuid:pk>/activity/",
        ProjectActivityListView.as_view(),
        name="project-activity",
    ),
]
