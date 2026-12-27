"""Portfolio workspace views: project and member showcase workflows."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsApprovedMember
from apps.portfolio.api.serializers import (
    ClientConsentSerializer,
    MemberShowcaseCreateSerializer,
    MemberShowcaseSerializer,
    MemberShowcaseUpdateSerializer,
    ProjectShowcaseCreateSerializer,
    ProjectShowcaseSerializer,
    ProjectShowcaseUpdateSerializer,
    ShowcaseRejectSerializer,
)
from apps.portfolio.selectors.portfolio_selectors import (
    get_member_showcases_queryset,
    get_project_showcases_queryset,
)
from apps.portfolio.services.member_showcase_service import (
    approve_member_showcase,
    assert_can_manage_member_showcase,
    create_member_showcase,
    get_member_showcase,
    publish_member_showcase,
    reject_member_showcase,
    submit_member_showcase,
    unpublish_member_showcase,
    update_member_showcase,
)
from apps.portfolio.services.project_showcase_service import (
    approve_project_showcase,
    assert_can_manage_project_showcase,
    create_project_showcase,
    get_project_showcase,
    publish_project_showcase,
    record_client_consent,
    reject_project_showcase,
    submit_project_showcase,
    unpublish_project_showcase,
    update_project_showcase,
)

# --- Project showcases --------------------------------------------------------------


class ProjectShowcaseListCreateView(generics.ListAPIView):
    permission_classes = [IsApprovedMember]
    serializer_class = ProjectShowcaseSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
            OpenApiParameter(
                "ordering",
                OpenApiTypes.STR,
                required=False,
                description=(
                    "One of created_at, updated_at, published_at, status, public_title "
                    "(prefix with '-' to descend)."
                ),
            ),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_project_showcases_queryset(
            user=self.request.user,
            status=params.get("status") or None,
            search=params.get("search") or None,
            ordering=params.get("ordering") or None,
        )

    @extend_schema(
        request=ProjectShowcaseCreateSerializer,
        responses={201: ProjectShowcaseSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = ProjectShowcaseCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        showcase = create_project_showcase(
            actor=request.user,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(
            ProjectShowcaseSerializer(showcase).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectShowcaseDetailView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(responses={200: ProjectShowcaseSerializer})
    def get(self, request: Request, pk) -> Response:
        showcase = get_project_showcase(pk)
        assert_can_manage_project_showcase(request.user, showcase)
        return Response(ProjectShowcaseSerializer(showcase).data)

    @extend_schema(
        request=ProjectShowcaseUpdateSerializer,
        responses={200: ProjectShowcaseSerializer},
    )
    def patch(self, request: Request, pk) -> Response:
        serializer = ProjectShowcaseUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        showcase = update_project_showcase(
            actor=request.user,
            showcase_id=pk,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(ProjectShowcaseSerializer(showcase).data)


class ProjectShowcaseSubmitView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: ProjectShowcaseSerializer})
    def post(self, request: Request, pk) -> Response:
        showcase = submit_project_showcase(
            actor=request.user,
            showcase_id=pk,
            request=request,
        )
        return Response(ProjectShowcaseSerializer(showcase).data)


class ProjectShowcaseApproveView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: ProjectShowcaseSerializer})
    def post(self, request: Request, pk) -> Response:
        showcase = approve_project_showcase(
            actor=request.user,
            showcase_id=pk,
            request=request,
        )
        return Response(ProjectShowcaseSerializer(showcase).data)


class ProjectShowcaseRejectView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=ShowcaseRejectSerializer, responses={200: ProjectShowcaseSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = ShowcaseRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        showcase = reject_project_showcase(
            actor=request.user,
            showcase_id=pk,
            review_notes=serializer.validated_data.get("review_notes", ""),
            request=request,
        )
        return Response(ProjectShowcaseSerializer(showcase).data)


class ProjectShowcasePublishView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: ProjectShowcaseSerializer})
    def post(self, request: Request, pk) -> Response:
        showcase = publish_project_showcase(
            actor=request.user,
            showcase_id=pk,
            request=request,
        )
        return Response(ProjectShowcaseSerializer(showcase).data)


class ProjectShowcaseUnpublishView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: ProjectShowcaseSerializer})
    def post(self, request: Request, pk) -> Response:
        showcase = unpublish_project_showcase(
            actor=request.user,
            showcase_id=pk,
            request=request,
        )
        return Response(ProjectShowcaseSerializer(showcase).data)


class ProjectShowcaseConsentView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=ClientConsentSerializer, responses={200: ProjectShowcaseSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = ClientConsentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        showcase = record_client_consent(
            actor=request.user,
            showcase_id=pk,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(ProjectShowcaseSerializer(showcase).data)


# --- Member showcases ---------------------------------------------------------------


class MemberShowcaseListCreateView(generics.ListAPIView):
    permission_classes = [IsApprovedMember]
    serializer_class = MemberShowcaseSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
            OpenApiParameter(
                "ordering",
                OpenApiTypes.STR,
                required=False,
                description=(
                    "One of created_at, updated_at, published_at, status, public_name "
                    "(prefix with '-' to descend)."
                ),
            ),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_member_showcases_queryset(
            user=self.request.user,
            status=params.get("status") or None,
            search=params.get("search") or None,
            ordering=params.get("ordering") or None,
        )

    @extend_schema(
        request=MemberShowcaseCreateSerializer,
        responses={201: MemberShowcaseSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = MemberShowcaseCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        showcase = create_member_showcase(
            actor=request.user,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(
            MemberShowcaseSerializer(showcase).data,
            status=status.HTTP_201_CREATED,
        )


class MemberShowcaseDetailView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(responses={200: MemberShowcaseSerializer})
    def get(self, request: Request, pk) -> Response:
        showcase = get_member_showcase(pk)
        assert_can_manage_member_showcase(request.user, showcase)
        return Response(MemberShowcaseSerializer(showcase).data)

    @extend_schema(
        request=MemberShowcaseUpdateSerializer,
        responses={200: MemberShowcaseSerializer},
    )
    def patch(self, request: Request, pk) -> Response:
        serializer = MemberShowcaseUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        showcase = update_member_showcase(
            actor=request.user,
            showcase_id=pk,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(MemberShowcaseSerializer(showcase).data)


class MemberShowcaseSubmitView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: MemberShowcaseSerializer})
    def post(self, request: Request, pk) -> Response:
        showcase = submit_member_showcase(
            actor=request.user,
            showcase_id=pk,
            request=request,
        )
        return Response(MemberShowcaseSerializer(showcase).data)


class MemberShowcaseApproveView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: MemberShowcaseSerializer})
    def post(self, request: Request, pk) -> Response:
        showcase = approve_member_showcase(
            actor=request.user,
            showcase_id=pk,
            request=request,
        )
        return Response(MemberShowcaseSerializer(showcase).data)


class MemberShowcaseRejectView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=ShowcaseRejectSerializer, responses={200: MemberShowcaseSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = ShowcaseRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        showcase = reject_member_showcase(
            actor=request.user,
            showcase_id=pk,
            review_notes=serializer.validated_data.get("review_notes", ""),
            request=request,
        )
        return Response(MemberShowcaseSerializer(showcase).data)


class MemberShowcasePublishView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: MemberShowcaseSerializer})
    def post(self, request: Request, pk) -> Response:
        showcase = publish_member_showcase(
            actor=request.user,
            showcase_id=pk,
            request=request,
        )
        return Response(MemberShowcaseSerializer(showcase).data)


class MemberShowcaseUnpublishView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: MemberShowcaseSerializer})
    def post(self, request: Request, pk) -> Response:
        showcase = unpublish_member_showcase(
            actor=request.user,
            showcase_id=pk,
            request=request,
        )
        return Response(MemberShowcaseSerializer(showcase).data)
