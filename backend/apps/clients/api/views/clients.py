"""Client record views: list/create, detail/update/archive, duplicate check."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsAdminOrCoAdminRole, IsApprovedMember
from apps.clients.api.serializers import (
    ClientDetailSerializer,
    ClientDuplicateQuerySerializer,
    ClientListSerializer,
    ClientWriteSerializer,
)
from apps.clients.selectors import get_client_detail_queryset, get_clients_queryset
from apps.clients.services.client_service import (
    archive_client,
    create_client,
    find_potential_duplicates,
    update_client,
)


def _split_duplicate_flag(validated_data: dict) -> tuple[dict, bool]:
    data = dict(validated_data)
    confirm_duplicate = data.pop("confirm_duplicate", False)
    return data, confirm_duplicate


class ClientListCreateView(generics.ListCreateAPIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAdminOrCoAdminRole()]
        return [IsApprovedMember()]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ClientWriteSerializer
        return ClientListSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("client_type", OpenApiTypes.STR, required=False),
            OpenApiParameter("service_type", OpenApiTypes.STR, required=False),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
            OpenApiParameter(
                "ordering",
                OpenApiTypes.STR,
                required=False,
                description=(
                    "One of name, created_at, updated_at, status (prefix with '-' to descend)."
                ),
            ),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_clients_queryset(
            status=params.get("status"),
            client_type=params.get("client_type"),
            service_type=params.get("service_type"),
            search=params.get("search") or None,
            ordering=params.get("ordering"),
        )

    @extend_schema(request=ClientWriteSerializer, responses={201: ClientDetailSerializer})
    def post(self, request: Request, *args, **kwargs) -> Response:
        serializer = ClientWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data, confirm_duplicate = _split_duplicate_flag(serializer.validated_data)
        client = create_client(
            actor=request.user,
            data=data,
            confirm_duplicate=confirm_duplicate,
            request=request,
        )
        return Response(
            ClientDetailSerializer(client).data,
            status=status.HTTP_201_CREATED,
        )


class ClientDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsApprovedMember()]
        return [IsAdminOrCoAdminRole()]

    def _get_client(self, pk):
        client = get_client_detail_queryset().filter(pk=pk).first()
        if client is None:
            raise NotFound("Client not found.")
        return client

    @extend_schema(responses={200: ClientDetailSerializer})
    def get(self, request: Request, pk) -> Response:
        return Response(ClientDetailSerializer(self._get_client(pk)).data)

    @extend_schema(request=ClientWriteSerializer, responses={200: ClientDetailSerializer})
    def patch(self, request: Request, pk) -> Response:
        serializer = ClientWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data, confirm_duplicate = _split_duplicate_flag(serializer.validated_data)
        client = update_client(
            actor=request.user,
            client_id=pk,
            data=data,
            confirm_duplicate=confirm_duplicate,
            request=request,
        )
        return Response(ClientDetailSerializer(self._get_client(client.id)).data)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request: Request, pk) -> Response:
        archive_client(actor=request.user, client_id=pk, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ClientDuplicateCheckView(APIView):
    """Read-only duplicate lookup used to warn before creating a client."""

    permission_classes = [IsApprovedMember]

    @extend_schema(
        parameters=[
            OpenApiParameter("email", OpenApiTypes.EMAIL, required=False),
            OpenApiParameter("phone", OpenApiTypes.STR, required=False),
            OpenApiParameter("exclude", OpenApiTypes.UUID, required=False),
        ],
        responses={200: ClientListSerializer(many=True)},
    )
    def get(self, request: Request) -> Response:
        query = ClientDuplicateQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        duplicates = find_potential_duplicates(
            email=query.validated_data.get("email"),
            phone=query.validated_data.get("phone"),
            exclude_id=query.validated_data.get("exclude"),
        )
        results = ClientListSerializer(duplicates, many=True).data
        return Response({"count": len(results), "results": results})
