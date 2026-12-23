"""Client activity timeline view."""

from rest_framework import generics

from apps.accounts.api.permissions import IsApprovedMember
from apps.clients.api.serializers import ClientActivitySerializer
from apps.clients.selectors import get_activity_queryset


class ClientActivityListView(generics.ListAPIView):
    permission_classes = [IsApprovedMember]
    serializer_class = ClientActivitySerializer

    def get_queryset(self):
        return get_activity_queryset(client_id=self.kwargs["pk"])
