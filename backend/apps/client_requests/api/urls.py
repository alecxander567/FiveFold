"""API URLs for the client requests domain (mounted under /api/v1/)."""

from django.urls import path

from apps.client_requests.api.views.links import FormLinkListCreateView, FormLinkRevokeView
from apps.client_requests.api.views.public import (
    PublicLinkFormView,
    PublicLinkSubmitView,
    PublicSiteFormView,
    PublicSiteSubmitView,
)
from apps.client_requests.api.views.submissions import (
    SubmissionAcceptView,
    SubmissionClarifyView,
    SubmissionConvertView,
    SubmissionDeclineView,
    SubmissionDetailView,
    SubmissionListView,
    SubmissionStartReviewView,
)
from apps.client_requests.api.views.templates import (
    TemplateDetailView,
    TemplateListCreateView,
    TemplateVersionCreateView,
)

urlpatterns = [
    path(
        "client-request-templates/",
        TemplateListCreateView.as_view(),
        name="client-request-template-list-create",
    ),
    path(
        "client-request-templates/<uuid:pk>/",
        TemplateDetailView.as_view(),
        name="client-request-template-detail",
    ),
    path(
        "client-request-templates/<uuid:pk>/versions/",
        TemplateVersionCreateView.as_view(),
        name="client-request-template-version-create",
    ),
    path(
        "client-request-links/",
        FormLinkListCreateView.as_view(),
        name="client-request-link-list-create",
    ),
    path(
        "client-request-links/<uuid:pk>/revoke/",
        FormLinkRevokeView.as_view(),
        name="client-request-link-revoke",
    ),
    path(
        "client-requests/submissions/",
        SubmissionListView.as_view(),
        name="client-request-submission-list",
    ),
    path(
        "client-requests/submissions/<uuid:pk>/",
        SubmissionDetailView.as_view(),
        name="client-request-submission-detail",
    ),
    path(
        "client-requests/submissions/<uuid:pk>/reviewing/",
        SubmissionStartReviewView.as_view(),
        name="client-request-submission-start-review",
    ),
    path(
        "client-requests/submissions/<uuid:pk>/clarify/",
        SubmissionClarifyView.as_view(),
        name="client-request-submission-clarify",
    ),
    path(
        "client-requests/submissions/<uuid:pk>/decline/",
        SubmissionDeclineView.as_view(),
        name="client-request-submission-decline",
    ),
    path(
        "client-requests/submissions/<uuid:pk>/accept/",
        SubmissionAcceptView.as_view(),
        name="client-request-submission-accept",
    ),
    path(
        "client-requests/submissions/<uuid:pk>/convert/",
        SubmissionConvertView.as_view(),
        name="client-request-submission-convert",
    ),
    path(
        "public/request-forms/site/",
        PublicSiteFormView.as_view(),
        name="public-request-form-site",
    ),
    path(
        "public/request-forms/site/submit/",
        PublicSiteSubmitView.as_view(),
        name="public-request-form-site-submit",
    ),
    path(
        "public/request-forms/<str:token>/",
        PublicLinkFormView.as_view(),
        name="public-request-form-link",
    ),
    path(
        "public/request-forms/<str:token>/submit/",
        PublicLinkSubmitView.as_view(),
        name="public-request-form-link-submit",
    ),
]
