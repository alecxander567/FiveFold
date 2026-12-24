"""Public request-form views (no account required).

These endpoints use no session authentication, so a signed-in team member can
also submit from the public site without CSRF complications. They are rate
limited with the public throttle scope and expose only safe fields.
"""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.client_requests.api.serializers import (
    PublicFormSerializer,
    PublicLinkFormSerializer,
    PublicSubmissionResponseSerializer,
    PublicSubmissionSerializer,
)
from apps.client_requests.selectors.form_selectors import get_default_template_version
from apps.client_requests.services.link_service import resolve_usable_link
from apps.client_requests.services.submission_service import submit_request_form
from common.exceptions import NotFoundError

SUBMISSION_RECEIVED = {
    "status": "received",
    "message": "Thank you! Your request was received. We will get back to you soon.",
}


class PublicFormBaseView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "public"


class PublicSiteFormView(PublicFormBaseView):
    """Return the default active website form."""

    @extend_schema(responses={200: PublicFormSerializer, 404: None})
    def get(self, request: Request) -> Response:
        version = get_default_template_version()
        if version is None or not version.template.is_active:
            raise NotFoundError("No active request form is configured.")
        return Response(PublicFormSerializer(version).data)


class PublicSiteSubmitView(PublicFormBaseView):
    """Submit the default website form without an account."""

    @extend_schema(
        request=PublicSubmissionSerializer,
        responses={201: PublicSubmissionResponseSerializer, 400: None, 429: None},
    )
    def post(self, request: Request) -> Response:
        serializer = PublicSubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        submit_request_form(
            raw_token=None,
            submitted_name=serializer.validated_data["submitted_name"],
            submitted_email=serializer.validated_data["submitted_email"],
            submitted_phone=serializer.validated_data.get("submitted_phone", ""),
            answers=serializer.validated_data.get("answers", {}),
            request=request,
        )
        return Response(SUBMISSION_RECEIVED, status=status.HTTP_201_CREATED)


class PublicLinkFormView(PublicFormBaseView):
    """Return the form for a generated secure link."""

    @extend_schema(responses={200: PublicLinkFormSerializer, 404: None, 410: None})
    def get(self, request: Request, token: str) -> Response:
        link = resolve_usable_link(token)
        return Response(
            PublicLinkFormSerializer(link.template_version, context={"link": link}).data
        )


class PublicLinkSubmitView(PublicFormBaseView):
    """Submit a generated secure link without an account."""

    @extend_schema(
        request=PublicSubmissionSerializer,
        responses={
            201: PublicSubmissionResponseSerializer,
            400: None,
            404: None,
            410: None,
            429: None,
        },
    )
    def post(self, request: Request, token: str) -> Response:
        serializer = PublicSubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        submit_request_form(
            raw_token=token,
            submitted_name=serializer.validated_data["submitted_name"],
            submitted_email=serializer.validated_data["submitted_email"],
            submitted_phone=serializer.validated_data.get("submitted_phone", ""),
            answers=serializer.validated_data.get("answers", {}),
            request=request,
        )
        return Response(SUBMISSION_RECEIVED, status=status.HTTP_201_CREATED)
