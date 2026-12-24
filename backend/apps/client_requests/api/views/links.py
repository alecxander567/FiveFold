"""Secure form link views (Administrator and Co-Administrator only)."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsAdminOrCoAdminRole
from apps.client_requests.api.serializers import (
    FormLinkCreatedSerializer,
    FormLinkCreateSerializer,
    FormLinkSerializer,
)
from apps.client_requests.selectors.form_selectors import get_links_queryset
from apps.client_requests.services.link_service import create_form_link, revoke_form_link


class FormLinkListCreateView(generics.ListAPIView):
    permission_classes = [IsAdminOrCoAdminRole]
    serializer_class = FormLinkSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("client", OpenApiTypes.UUID, required=False),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_links_queryset(
            status=params.get("status") or None,
            client_id=params.get("client") or None,
            search=params.get("search") or None,
        )

    @extend_schema(request=FormLinkCreateSerializer, responses={201: FormLinkCreatedSerializer})
    def post(self, request: Request) -> Response:
        serializer = FormLinkCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data.pop("expires_in_days", None)
        link, raw_token = create_form_link(
            actor=request.user,
            request=request,
            **data,
        )
        return Response(
            FormLinkCreatedSerializer(link, context={"raw_token": raw_token}).data,
            status=status.HTTP_201_CREATED,
        )


class FormLinkRevokeView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=None, responses={200: FormLinkSerializer})
    def post(self, request: Request, pk) -> Response:
        link = revoke_form_link(actor=request.user, link_id=pk, request=request)
        return Response(FormLinkSerializer(link).data)
