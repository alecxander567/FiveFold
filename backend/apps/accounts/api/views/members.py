"""Member directory, approval, and role views."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsAdminOrCoAdminRole, IsAdminRole, IsApprovedMember
from apps.accounts.api.serializers.member import (
    MemberRejectSerializer,
    RoleChangeSerializer,
)
from apps.accounts.api.serializers.user import TeamMemberSerializer
from apps.accounts.selectors.member_selectors import get_members_queryset
from apps.accounts.services.member_service import (
    activate_member,
    approve_member,
    change_role,
    reject_member,
    suspend_member,
)


class MemberListView(generics.ListAPIView):
    permission_classes = [IsApprovedMember]
    serializer_class = TeamMemberSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("approval_status", OpenApiTypes.STR, required=False),
            OpenApiParameter("role", OpenApiTypes.STR, required=False),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_members_queryset(
            viewer=self.request.user,
            approval_status=params.get("approval_status"),
            role=params.get("role"),
            search=params.get("search") or None,
        )


class MemberDetailView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(responses={200: TeamMemberSerializer})
    def get(self, request: Request, pk) -> Response:
        member = get_members_queryset(viewer=request.user).filter(pk=pk).first()
        if member is None:
            raise NotFound("Member not found.")
        return Response(TeamMemberSerializer(member).data)


class ApproveMemberView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=None, responses={200: TeamMemberSerializer})
    def post(self, request: Request, pk) -> Response:
        user = approve_member(actor=request.user, user_id=pk, request=request)
        return Response(TeamMemberSerializer(user).data)


class RejectMemberView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=MemberRejectSerializer, responses={200: TeamMemberSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = MemberRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = reject_member(
            actor=request.user,
            user_id=pk,
            review_notes=serializer.validated_data.get("review_notes", ""),
            request=request,
        )
        return Response(TeamMemberSerializer(user).data)


class SuspendMemberView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=None, responses={200: TeamMemberSerializer})
    def post(self, request: Request, pk) -> Response:
        user = suspend_member(actor=request.user, user_id=pk, request=request)
        return Response(TeamMemberSerializer(user).data)


class ActivateMemberView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=None, responses={200: TeamMemberSerializer})
    def post(self, request: Request, pk) -> Response:
        user = activate_member(actor=request.user, user_id=pk, request=request)
        return Response(TeamMemberSerializer(user).data)


class MemberRoleView(APIView):
    permission_classes = [IsAdminRole]

    @extend_schema(request=RoleChangeSerializer, responses={200: TeamMemberSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = RoleChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = change_role(
            actor=request.user,
            user_id=pk,
            new_role=serializer.validated_data["role"],
            request=request,
        )
        return Response(TeamMemberSerializer(user).data)
