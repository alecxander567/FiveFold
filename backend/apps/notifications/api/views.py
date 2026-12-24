"""Notification views for the signed-in recipient."""

from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsApprovedMember
from apps.notifications.api.serializers import NotificationSerializer
from apps.notifications.selectors.notification_selectors import (
    get_notifications_queryset,
)
from common.exceptions import NotFoundError


class NotificationListView(generics.ListAPIView):
    """List the signed-in member's in-app notifications."""

    permission_classes = [IsAuthenticated, IsApprovedMember]
    serializer_class = NotificationSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "unread",
                OpenApiTypes.BOOL,
                required=False,
                description="Set to true to return only unread notifications.",
            ),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        unread = str(self.request.query_params.get("unread", "")).lower() in {
            "1",
            "true",
            "yes",
        }
        return get_notifications_queryset(recipient_id=self.request.user.id, unread=unread)


class NotificationMarkReadView(APIView):
    permission_classes = [IsAuthenticated, IsApprovedMember]

    @extend_schema(request=None, responses={200: NotificationSerializer})
    def post(self, request: Request, pk) -> Response:
        notification = (
            get_notifications_queryset(recipient_id=request.user.id).filter(pk=pk).first()
        )
        if notification is None:
            raise NotFoundError("Notification not found.")
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response(NotificationSerializer(notification).data)
