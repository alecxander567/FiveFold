"""Private submission review and conversion views."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsAdminOrCoAdminRole, IsApprovedMember
from apps.client_requests.api.serializers import (
    SubmissionAcceptSerializer,
    SubmissionClarifySerializer,
    SubmissionDeclineSerializer,
    SubmissionDetailSerializer,
    SubmissionListSerializer,
)
from apps.client_requests.selectors.form_selectors import (
    get_submission_detail_queryset,
    get_submissions_queryset,
)
from apps.client_requests.services.submission_seen_service import (
    get_unseen_submission_count,
    mark_submissions_seen,
)
from apps.client_requests.services.submission_service import (
    accept_submission,
    decline_submission,
    request_clarification,
    start_review,
)
from apps.projects.api.serializers import ProjectDetailSerializer, SubmissionConvertSerializer
from apps.projects.selectors.project_selectors import get_project_detail_queryset
from apps.projects.services.project_service import convert_submission_to_project
from common.exceptions import NotFoundError


def _get_detail(submission_id: object):
    submission = get_submission_detail_queryset().filter(pk=submission_id).first()
    if submission is None:
        raise NotFoundError("Submission not found.")
    return submission


class SubmissionListView(generics.ListAPIView):
    """Approved members can read submissions; admin actions are separate."""

    permission_classes = [IsApprovedMember]
    serializer_class = SubmissionListSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("client", OpenApiTypes.UUID, required=False),
            OpenApiParameter("template", OpenApiTypes.UUID, required=False),
            OpenApiParameter(
                "source",
                OpenApiTypes.STR,
                required=False,
                description="Filter by 'website' or 'form_link'.",
            ),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
            OpenApiParameter(
                "ordering",
                OpenApiTypes.STR,
                required=False,
                description=(
                    "One of submitted_at, status, reviewed_at (prefix with '-' to descend)."
                ),
            ),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_submissions_queryset(
            status=params.get("status") or None,
            client_id=params.get("client") or None,
            template_id=params.get("template") or None,
            source=params.get("source") or None,
            search=params.get("search") or None,
            ordering=params.get("ordering") or None,
        )


class SubmissionUnseenCountView(APIView):
    """Count submissions the signed-in member has not seen yet."""

    permission_classes = [IsApprovedMember]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        count = get_unseen_submission_count(user=request.user)
        return Response({"count": count})


class SubmissionMarkSeenView(APIView):
    """Mark the signed-in member's current submissions as seen."""

    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        updated = mark_submissions_seen(user=request.user)
        return Response({"updated": updated})


class SubmissionDetailView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(responses={200: SubmissionDetailSerializer})
    def get(self, request: Request, pk) -> Response:
        return Response(SubmissionDetailSerializer(_get_detail(pk)).data)


class SubmissionStartReviewView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=None, responses={200: SubmissionDetailSerializer})
    def post(self, request: Request, pk) -> Response:
        start_review(actor=request.user, submission_id=pk, request=request)
        return Response(SubmissionDetailSerializer(_get_detail(pk)).data)


class SubmissionClarifyView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=SubmissionClarifySerializer, responses={200: SubmissionDetailSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = SubmissionClarifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_clarification(
            actor=request.user,
            submission_id=pk,
            review_notes=serializer.validated_data["review_notes"],
            request=request,
        )
        return Response(SubmissionDetailSerializer(_get_detail(pk)).data)


class SubmissionDeclineView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=SubmissionDeclineSerializer, responses={200: SubmissionDetailSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = SubmissionDeclineSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        decline_submission(
            actor=request.user,
            submission_id=pk,
            review_notes=serializer.validated_data.get("review_notes", ""),
            request=request,
        )
        return Response(SubmissionDetailSerializer(_get_detail(pk)).data)


class SubmissionAcceptView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=SubmissionAcceptSerializer, responses={200: SubmissionDetailSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = SubmissionAcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        accept_submission(
            actor=request.user,
            submission_id=pk,
            client_id=data.get("client_id"),
            confirm_duplicate=data.get("confirm_duplicate", False),
            review_notes=data.get("review_notes") if "review_notes" in data else None,
            request=request,
        )
        return Response(SubmissionDetailSerializer(_get_detail(pk)).data)


class SubmissionConvertView(APIView):
    """Convert an accepted submission into a project (once)."""

    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=SubmissionConvertSerializer, responses={201: ProjectDetailSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = SubmissionConvertSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = convert_submission_to_project(
            actor=request.user,
            submission_id=pk,
            overrides=serializer.validated_data,
            request=request,
        )
        instance = get_project_detail_queryset().get(pk=project.pk)
        return Response(ProjectDetailSerializer(instance).data, status=status.HTTP_201_CREATED)
