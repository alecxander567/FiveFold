"""API URLs for the tasks domain (mounted under /api/v1/)."""

from django.urls import path

from apps.tasks.api.views.tasks import (
    TaskAssignView,
    TaskBulkCreateView,
    TaskCommentListCreateView,
    TaskCompletionApproveView,
    TaskCompletionDeclineView,
    TaskCompletionListCreateView,
    TaskDetailView,
    TaskListCreateView,
    TaskMarkSeenView,
    TaskStatusView,
    TaskUnseenCountView,
)

urlpatterns = [
    path("tasks/", TaskListCreateView.as_view(), name="task-list-create"),
    path("tasks/bulk/", TaskBulkCreateView.as_view(), name="task-bulk-create"),
    path("tasks/unseen/", TaskUnseenCountView.as_view(), name="task-unseen-count"),
    path("tasks/mark-seen/", TaskMarkSeenView.as_view(), name="task-mark-seen"),
    path("tasks/<uuid:pk>/", TaskDetailView.as_view(), name="task-detail"),
    path("tasks/<uuid:pk>/status/", TaskStatusView.as_view(), name="task-status"),
    path("tasks/<uuid:pk>/assign/", TaskAssignView.as_view(), name="task-assign"),
    path(
        "tasks/<uuid:pk>/completions/",
        TaskCompletionListCreateView.as_view(),
        name="task-completion-list-create",
    ),
    path(
        "tasks/<uuid:pk>/completions/<uuid:completion_pk>/approve/",
        TaskCompletionApproveView.as_view(),
        name="task-completion-approve",
    ),
    path(
        "tasks/<uuid:pk>/completions/<uuid:completion_pk>/decline/",
        TaskCompletionDeclineView.as_view(),
        name="task-completion-decline",
    ),
    path(
        "tasks/<uuid:pk>/comments/",
        TaskCommentListCreateView.as_view(),
        name="task-comment-list-create",
    ),
]
