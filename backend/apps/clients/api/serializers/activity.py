"""Client activity timeline serializer."""

from rest_framework import serializers

from apps.clients.models import ClientActivity


class ClientActivitySerializer(serializers.ModelSerializer):
    actor_email = serializers.SerializerMethodField()

    class Meta:
        model = ClientActivity
        fields = ["id", "action", "summary", "metadata", "actor_email", "created_at"]
        read_only_fields = fields

    def get_actor_email(self, obj: ClientActivity) -> str | None:
        return obj.actor.email if obj.actor else None
