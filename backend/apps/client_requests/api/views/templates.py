"""Request template and version views."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsAdminOrCoAdminRole, IsApprovedMember
from apps.client_requests.api.serializers import (
    TemplateCreateSerializer,
    TemplateDetailSerializer,
    TemplateListSerializer,
    TemplateUpdateSerializer,
    TemplateVersionCreateSerializer,
    TemplateVersionSerializer,
)
from apps.client_requests.selectors.form_selectors import (
    get_template_detail_queryset,
    get_templates_queryset,
)
from apps.client_requests.services.template_service import (
    create_template,
    create_template_version,
    update_template,
)
from common.exceptions import NotFoundError


def _get_template_detail(template_id: object):
    template = get_template_detail_queryset().filter(pk=template_id).first()
    if template is None:
        raise NotFoundError("Request template not found.")
    return template


class TemplateListCreateView(generics.ListAPIView):
    """List templates (approved members) and create templates (admin roles)."""

    serializer_class = TemplateListSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAdminOrCoAdminRole()]
        return [IsApprovedMember()]

    @extend_schema(
        parameters=[
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
            OpenApiParameter("is_active", OpenApiTypes.BOOL, required=False),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_templates_queryset(
            search=params.get("search") or None,
            is_active=params.get("is_active"),
        )

    @extend_schema(request=TemplateCreateSerializer, responses={201: TemplateDetailSerializer})
    def post(self, request: Request) -> Response:
        serializer = TemplateCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        questions = data.pop("questions", None)
        template = create_template(
            actor=request.user,
            data=data,
            questions=questions,
            request=request,
        )
        return Response(
            TemplateDetailSerializer(_get_template_detail(template.id)).data,
            status=status.HTTP_201_CREATED,
        )


class TemplateDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsApprovedMember()]
        return [IsAdminOrCoAdminRole()]

    @extend_schema(responses={200: TemplateDetailSerializer})
    def get(self, request: Request, pk) -> Response:
        return Response(TemplateDetailSerializer(_get_template_detail(pk)).data)

    @extend_schema(request=TemplateUpdateSerializer, responses={200: TemplateDetailSerializer})
    def patch(self, request: Request, pk) -> Response:
        serializer = TemplateUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        update_template(
            actor=request.user,
            template_id=pk,
            data=serializer.validated_data,
            request=request,
        )
        return Response(TemplateDetailSerializer(_get_template_detail(pk)).data)


class TemplateVersionCreateView(APIView):
    """Create the next immutable version of a template."""

    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(
        request=TemplateVersionCreateSerializer,
        responses={201: TemplateVersionSerializer},
    )
    def post(self, request: Request, pk) -> Response:
        serializer = TemplateVersionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        questions = serializer.validated_data.get("questions")
        version = create_template_version(
            actor=request.user,
            template_id=pk,
            questions=questions,
            request=request,
        )
        return Response(TemplateVersionSerializer(version).data, status=status.HTTP_201_CREATED)
