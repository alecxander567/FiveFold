"""Join request views."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import (
    IsAdminOrCoAdminRole,
    IsJoinRequestOwnerOrAdmin,
)
from apps.accounts.api.serializers.member_request import (
    MemberRequestCreateSerializer,
    MemberRequestReviewSerializer,
    MemberRequestSerializer,
)
from apps.accounts.selectors.member_selectors import get_visible_member_requests_queryset
from apps.accounts.services.member_request_service import (
    approve_join_request,
    reject_join_request,
    submit_join_request,
    withdraw_join_request,
)


class MemberRequestListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return MemberRequestCreateSerializer
        return MemberRequestSerializer

    @extend_schema(parameters=[OpenApiParameter("status", OpenApiTypes.STR, required=False)])
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return get_visible_member_requests_queryset(
            viewer=self.request.user,
            status=self.request.query_params.get("status"),
        )

    @extend_schema(
        request=MemberRequestCreateSerializer,
        responses={201: MemberRequestSerializer},
    )
    def post(self, request: Request, *args, **kwargs) -> Response:
        serializer = MemberRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member_request = submit_join_request(
            user=request.user,
            request=request,
            **serializer.validated_data,
        )
        return Response(
            MemberRequestSerializer(member_request).data,
            status=status.HTTP_201_CREATED,
        )


class MemberRequestDetailView(APIView):
    permission_classes = [IsAuthenticated, IsJoinRequestOwnerOrAdmin]

    @extend_schema(responses={200: MemberRequestSerializer})
    def get(self, request: Request, pk) -> Response:
        member_request = (
            get_visible_member_requests_queryset(viewer=request.user).filter(pk=pk).first()
        )
        if member_request is None:
            raise NotFound("Join request not found.")
        self.check_object_permissions(request, member_request)
        return Response(MemberRequestSerializer(member_request).data)


class MemberRequestWithdrawView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: MemberRequestSerializer})
    def post(self, request: Request, pk) -> Response:
        member_request = withdraw_join_request(
            user=request.user,
            request_id=pk,
            request=request,
        )
        return Response(MemberRequestSerializer(member_request).data)


class MemberRequestApproveView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=MemberRequestReviewSerializer, responses={200: MemberRequestSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = MemberRequestReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member_request = approve_join_request(
            actor=request.user,
            request_id=pk,
            review_notes=serializer.validated_data.get("review_notes", ""),
            request=request,
        )
        return Response(MemberRequestSerializer(member_request).data)


class MemberRequestRejectView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=MemberRequestReviewSerializer, responses={200: MemberRequestSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = MemberRequestReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member_request = reject_join_request(
            actor=request.user,
            request_id=pk,
            review_notes=serializer.validated_data.get("review_notes", ""),
            request=request,
        )
        return Response(MemberRequestSerializer(member_request).data)
