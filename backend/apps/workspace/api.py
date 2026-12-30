from datetime import timedelta

from django.contrib.auth import update_session_auth_hash
from django.db import transaction
from django.urls import path
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsApprovedMember
from apps.accounts.services.auth_service import validate_password_strength
from apps.audit.services import record_audit_event
from apps.projects.models import Project
from apps.workspace.services import (
    MANILA,
    calendar_feed,
    event_data,
    overview_data,
    save_event,
)


class EventWriteSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    details = serializers.CharField(required=False, allow_blank=True, max_length=10000)
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.all(),
        required=False,
        allow_null=True,
    )
    starts_at = serializers.DateTimeField(default_timezone=MANILA)
    ends_at = serializers.DateTimeField(default_timezone=MANILA)
    all_day = serializers.BooleanField(required=False)
    cancelled = serializers.BooleanField(required=False)


class CalendarRangeSerializer(serializers.Serializer):
    start = serializers.DateField()
    end = serializers.DateField()

    def validate(self, attrs):
        if not 0 <= (attrs["end"] - attrs["start"]).days <= 93:
            raise serializers.ValidationError("Choose a date range of at most 94 days.")
        return attrs


class CalendarView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(parameters=[CalendarRangeSerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        today = timezone.localtime(timezone.now(), MANILA).date()
        serializer = CalendarRangeSerializer(
            data={
                "start": request.query_params.get("start", today.isoformat()),
                "end": request.query_params.get("end", (today + timedelta(days=31)).isoformat()),
            }
        )
        serializer.is_valid(raise_exception=True)
        items = calendar_feed(request.user, **serializer.validated_data)
        return Response(
            {"items": items[:1000], "truncated": len(items) > 1000, "timezone": "Asia/Manila"}
        )

    @extend_schema(request=EventWriteSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = EventWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = save_event(actor=request.user, data=serializer.validated_data)
        return Response(event_data(event, request.user), status=201)


class CalendarEventView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=EventWriteSerializer, responses=OpenApiTypes.OBJECT)
    def patch(self, request, pk):
        serializer = EventWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        event = save_event(actor=request.user, event_id=pk, data=serializer.validated_data)
        return Response(event_data(event, request.user))


class OverviewView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(overview_data(request.user))


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)


class PasswordChangeView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=PasswordChangeSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if not request.user.check_password(data["current_password"]):
            raise serializers.ValidationError(
                {"current_password": "Current password is incorrect."}
            )
        if data["password"] != data["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        validate_password_strength(data["password"], request.user)
        with transaction.atomic():
            request.user.set_password(data["password"])
            request.user.save(update_fields=["password"])
            update_session_auth_hash(request, request.user)
            record_audit_event(
                action="account.password_changed",
                actor=request.user,
                target_type="user",
                target_id=request.user.id,
                request=request,
            )
        return Response({"message": "Your password has been changed."})


urlpatterns = [
    path("workspace/overview/", OverviewView.as_view(), name="workspace-overview"),
    path("calendar/", CalendarView.as_view(), name="calendar"),
    path("calendar/<uuid:pk>/", CalendarEventView.as_view(), name="calendar-event"),
    path("auth/password-change/", PasswordChangeView.as_view(), name="password-change"),
]
