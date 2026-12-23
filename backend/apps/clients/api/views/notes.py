"""Private internal client note views (Administrator/Co-Administrator only)."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsAdminOrCoAdminRole
from apps.clients.api.serializers import ClientNoteSerializer, ClientNoteWriteSerializer
from apps.clients.selectors import get_notes_queryset
from apps.clients.services.client_service import get_client
from apps.clients.services.note_service import create_note, delete_note


class ClientNoteListCreateView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(responses={200: ClientNoteSerializer(many=True)})
    def get(self, request: Request, pk) -> Response:
        client = get_client(pk)
        notes = get_notes_queryset(client_id=client.id)
        return Response(ClientNoteSerializer(notes, many=True).data)

    @extend_schema(request=ClientNoteWriteSerializer, responses={201: ClientNoteSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = ClientNoteWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        note = create_note(
            actor=request.user,
            client_id=pk,
            data=serializer.validated_data,
            request=request,
        )
        return Response(ClientNoteSerializer(note).data, status=status.HTTP_201_CREATED)


class ClientNoteDetailView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=None, responses={204: None})
    def delete(self, request: Request, pk, note_pk) -> Response:
        delete_note(
            actor=request.user,
            client_id=pk,
            note_id=note_pk,
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
