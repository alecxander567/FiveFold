"""API URLs for the clients domain (mounted under /api/v1/)."""

from django.urls import path

from apps.clients.api.views import (
    ClientActivityListView,
    ClientContactDetailView,
    ClientContactListCreateView,
    ClientDetailView,
    ClientDuplicateCheckView,
    ClientListCreateView,
    ClientNoteDetailView,
    ClientNoteListCreateView,
)

urlpatterns = [
    path("clients/", ClientListCreateView.as_view(), name="client-list-create"),
    path(
        "clients/check-duplicate/",
        ClientDuplicateCheckView.as_view(),
        name="client-check-duplicate",
    ),
    path("clients/<uuid:pk>/", ClientDetailView.as_view(), name="client-detail"),
    path(
        "clients/<uuid:pk>/contacts/",
        ClientContactListCreateView.as_view(),
        name="client-contact-list-create",
    ),
    path(
        "clients/<uuid:pk>/contacts/<uuid:contact_pk>/",
        ClientContactDetailView.as_view(),
        name="client-contact-detail",
    ),
    path(
        "clients/<uuid:pk>/notes/",
        ClientNoteListCreateView.as_view(),
        name="client-note-list-create",
    ),
    path(
        "clients/<uuid:pk>/notes/<uuid:note_pk>/",
        ClientNoteDetailView.as_view(),
        name="client-note-detail",
    ),
    path(
        "clients/<uuid:pk>/activity/",
        ClientActivityListView.as_view(),
        name="client-activity",
    ),
]
