"""Public health and readiness endpoints.

Health endpoints never require authentication and never expose configuration,
credentials, or exception details.
"""

from django.db import connection
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

HealthResponse = inline_serializer(
    name="HealthResponse",
    fields={"status": serializers.CharField()},
)

ReadinessResponse = inline_serializer(
    name="ReadinessResponse",
    fields={
        "status": serializers.CharField(),
        "database": serializers.CharField(),
    },
)


@extend_schema(responses={200: HealthResponse})
@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request: Request) -> Response:
    """Liveness probe: the process is running and can answer requests."""
    return Response({"status": "ok"})


@extend_schema(responses={200: ReadinessResponse, 503: ReadinessResponse})
@api_view(["GET"])
@permission_classes([AllowAny])
def readiness_check(request: Request) -> Response:
    """Readiness probe: the process can reach the configured database."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # noqa: BLE001 - never leak driver details to the caller
        return Response(
            {"status": "unavailable", "database": "error"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return Response({"status": "ok", "database": "ok"})
