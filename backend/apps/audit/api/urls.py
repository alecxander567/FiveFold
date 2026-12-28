"""API URLs for the audit domain (mounted under /api/v1/)."""

from django.urls import path

from apps.audit.api.views import AuditEventDetailView, AuditEventListView

urlpatterns = [
    path("audit/events/", AuditEventListView.as_view(), name="audit-event-list"),
    path("audit/events/<uuid:pk>/", AuditEventDetailView.as_view(), name="audit-event-detail"),
]
