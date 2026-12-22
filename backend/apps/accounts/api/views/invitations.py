"""Invitation management views."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsAdminOrCoAdminRole
from apps.accounts.api.serializers.auth import InvitationCreateSerializer
from apps.accounts.api.serializers.invitation import (
    InvitationCreatedSerializer,
    InvitationSerializer,
)
from apps.accounts.api.serializers.user import UserSerializer
from apps.accounts.selectors.member_selectors import (
    get_invitations_for_user,
    get_invitations_queryset,
)
from apps.accounts.services.invitation_service import (
    accept_invitation_by_id,
    create_invitation,
    revoke_invitation,
)


class InvitationListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAdminOrCoAdminRole]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return InvitationCreateSerializer
        return InvitationSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_invitations_queryset(
            status=params.get("status"),
            search=params.get("search") or None,
        )

    @extend_schema(
        request=InvitationCreateSerializer,
        responses={201: InvitationCreatedSerializer},
    )
    def post(self, request: Request, *args, **kwargs) -> Response:
        serializer = InvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation, raw_token = create_invitation(
            actor=request.user,
            request=request,
            **serializer.validated_data,
        )
        response_serializer = InvitationCreatedSerializer(
            invitation,
            context={"raw_token": raw_token, "request": request},
        )
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class MyInvitationListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = InvitationSerializer

    @extend_schema(parameters=[OpenApiParameter("status", OpenApiTypes.STR, required=False)])
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return get_invitations_for_user(
            user=self.request.user,
            status=self.request.query_params.get("status"),
        )


class InvitationAcceptInAppView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: UserSerializer})
    def post(self, request: Request, pk) -> Response:
        user = accept_invitation_by_id(
            invitation_id=pk,
            user=request.user,
            request=request,
        )
        return Response(UserSerializer(user).data)


class InvitationRevokeView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=None, responses={200: InvitationSerializer})
    def post(self, request: Request, pk) -> Response:
        invitation = revoke_invitation(
            actor=request.user,
            invitation_id=pk,
            request=request,
        )
        return Response(InvitationSerializer(invitation).data)
