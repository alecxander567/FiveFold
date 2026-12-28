"""Audit log views.

Audit records are append-only and contain sensitive administrative and
financial history, so every endpoint is restricted to Administrators and
Co-Administrators.
"""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsAdminOrCoAdminRole
from apps.audit.api.serializers import AuditEventSerializer
from apps.audit.selectors.audit_selectors import get_audit_events_queryset
from common.exceptions import NotFoundError


class AuditEventListView(generics.ListAPIView):
    permission_classes = [IsAdminOrCoAdminRole]
    serializer_class = AuditEventSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("actor", OpenApiTypes.UUID, required=False),
            OpenApiParameter("action", OpenApiTypes.STR, required=False),
            OpenApiParameter("target_type", OpenApiTypes.STR, required=False),
            OpenApiParameter("target_id", OpenApiTypes.STR, required=False),
            OpenApiParameter("request_id", OpenApiTypes.STR, required=False),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
            OpenApiParameter(
                "ordering",
                OpenApiTypes.STR,
                required=False,
                description=(
                    "One of created_at, action, target_type (prefix with '-' to descend)."
                ),
            ),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_audit_events_queryset(
            actor_id=params.get("actor") or None,
            action=params.get("action") or None,
            target_type=params.get("target_type") or None,
            target_id=params.get("target_id") or None,
            request_id=params.get("request_id") or None,
            search=params.get("search") or None,
            ordering=params.get("ordering") or None,
        )


class AuditEventDetailView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(responses={200: AuditEventSerializer, 404: None})
    def get(self, request: Request, pk) -> Response:
        event = get_audit_events_queryset().filter(pk=pk).first()
        if event is None:
            raise NotFoundError("Audit event not found.")
        return Response(AuditEventSerializer(event).data)
