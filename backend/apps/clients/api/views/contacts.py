"""Client contact views."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsAdminOrCoAdminRole, IsApprovedMember
from apps.clients.api.serializers import (
    ClientContactSerializer,
    ClientContactWriteSerializer,
)
from apps.clients.selectors import get_contacts_queryset
from apps.clients.services.client_service import get_client
from apps.clients.services.contact_service import (
    create_contact,
    delete_contact,
    get_contact,
    update_contact,
)


class ClientContactListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAdminOrCoAdminRole()]
        return [IsApprovedMember()]

    @extend_schema(responses={200: ClientContactSerializer(many=True)})
    def get(self, request: Request, pk) -> Response:
        client = get_client(pk)
        contacts = get_contacts_queryset(client_id=client.id)
        return Response(ClientContactSerializer(contacts, many=True).data)

    @extend_schema(request=ClientContactWriteSerializer, responses={201: ClientContactSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = ClientContactWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        contact = create_contact(
            actor=request.user,
            client_id=pk,
            data=serializer.validated_data,
            request=request,
        )
        return Response(
            ClientContactSerializer(contact).data,
            status=status.HTTP_201_CREATED,
        )


class ClientContactDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsApprovedMember()]
        return [IsAdminOrCoAdminRole()]

    @extend_schema(responses={200: ClientContactSerializer})
    def get(self, request: Request, pk, contact_pk) -> Response:
        contact = get_contact(client_id=pk, contact_id=contact_pk)
        return Response(ClientContactSerializer(contact).data)

    @extend_schema(request=ClientContactWriteSerializer, responses={200: ClientContactSerializer})
    def patch(self, request: Request, pk, contact_pk) -> Response:
        serializer = ClientContactWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        contact = update_contact(
            actor=request.user,
            client_id=pk,
            contact_id=contact_pk,
            data=serializer.validated_data,
            request=request,
        )
        return Response(ClientContactSerializer(contact).data)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request: Request, pk, contact_pk) -> Response:
        delete_contact(
            actor=request.user,
            client_id=pk,
            contact_id=contact_pk,
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
