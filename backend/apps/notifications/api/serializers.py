from rest_framework import serializers

from apps.notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "event_type",
            "title",
            "body",
            "target_type",
            "target_id",
            "read_at",
            "created_at",
        ]
        read_only_fields = fields


class NotificationPreferenceSerializer(serializers.Serializer):
    event_type = serializers.CharField(read_only=True)
    in_app_enabled = serializers.BooleanField(read_only=True)
    email_enabled = serializers.BooleanField(read_only=True)


class NotificationPreferenceUpdateSerializer(serializers.Serializer):
    in_app_enabled = serializers.BooleanField(required=False)
    email_enabled = serializers.BooleanField(required=False)

    def validate(self, attrs):
        if "in_app_enabled" not in attrs and "email_enabled" not in attrs:
            raise serializers.ValidationError("Provide in_app_enabled or email_enabled.")
        return attrs
