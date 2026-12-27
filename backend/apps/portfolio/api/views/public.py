"""Public portfolio views (no account required).

Only published showcases are returned. Public serializers use an explicit
field allowlist and never expose internal project, client, or review data.
"""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.portfolio.api.serializers import (
    PublicMemberShowcaseSerializer,
    PublicProjectShowcaseSerializer,
)
from apps.portfolio.selectors.portfolio_selectors import (
    get_published_member_showcases_queryset,
    get_published_project_showcases_queryset,
)
from common.exceptions import NotFoundError


class PublicPortfolioListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "public"


class PublicPortfolioDetailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "public"


class PublicProjectShowcaseListView(PublicPortfolioListView):
    serializer_class = PublicProjectShowcaseSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
            OpenApiParameter("tag", OpenApiTypes.STR, required=False),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_published_project_showcases_queryset(
            search=params.get("search") or None,
            tag=params.get("tag") or None,
        )


class PublicProjectShowcaseDetailView(PublicPortfolioDetailView):
    @extend_schema(responses={200: PublicProjectShowcaseSerializer, 404: None})
    def get(self, request: Request, pk) -> Response:
        showcase = get_published_project_showcases_queryset().filter(pk=pk).first()
        if showcase is None:
            raise NotFoundError("Project showcase not found.")
        return Response(PublicProjectShowcaseSerializer(showcase).data)


class PublicMemberShowcaseListView(PublicPortfolioListView):
    serializer_class = PublicMemberShowcaseSerializer

    @extend_schema(parameters=[OpenApiParameter("search", OpenApiTypes.STR, required=False)])
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_published_member_showcases_queryset(search=params.get("search") or None)


class PublicMemberShowcaseDetailView(PublicPortfolioDetailView):
    @extend_schema(responses={200: PublicMemberShowcaseSerializer, 404: None})
    def get(self, request: Request, pk) -> Response:
        showcase = get_published_member_showcases_queryset().filter(pk=pk).first()
        if showcase is None:
            raise NotFoundError("Member showcase not found.")
        return Response(PublicMemberShowcaseSerializer(showcase).data)
