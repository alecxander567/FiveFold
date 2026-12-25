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
from apps.notifications.api.serializers import (
    NotificationPreferenceSerializer,
    NotificationPreferenceUpdateSerializer,
    NotificationSerializer,
)
from apps.notifications.selectors.notification_selectors import (
    get_notifications_queryset,
)
from apps.notifications.services.notification_service import (
    mark_all_notifications_read,
    mark_notification_read,
)
from apps.notifications.services.preference_service import (
    get_user_preferences,
    update_user_preference,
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
        return Response(
            NotificationSerializer(mark_notification_read(notification=notification)).data
        )


class NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticated, IsApprovedMember]

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        updated = mark_all_notifications_read(user=request.user)
        return Response({"updated": updated, "read_at": timezone.now().isoformat()})


class NotificationPreferenceListView(APIView):
    permission_classes = [IsAuthenticated, IsApprovedMember]

    @extend_schema(responses={200: NotificationPreferenceSerializer(many=True)})
    def get(self, request: Request) -> Response:
        preferences = get_user_preferences(user=request.user)
        return Response(NotificationPreferenceSerializer(preferences, many=True).data)


class NotificationPreferenceDetailView(APIView):
    permission_classes = [IsAuthenticated, IsApprovedMember]

    @extend_schema(
        request=NotificationPreferenceUpdateSerializer,
        responses={200: NotificationPreferenceSerializer},
    )
    def patch(self, request: Request, event_type: str) -> Response:
        serializer = NotificationPreferenceUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        preference = update_user_preference(
            user=request.user,
            event_type=event_type,
            in_app_enabled=serializer.validated_data.get("in_app_enabled"),
            email_enabled=serializer.validated_data.get("email_enabled"),
        )
        return Response(
            NotificationPreferenceSerializer(
                {
                    "event_type": preference.event_type,
                    "in_app_enabled": preference.in_app_enabled,
                    "email_enabled": preference.email_enabled,
                }
            ).data
        )
