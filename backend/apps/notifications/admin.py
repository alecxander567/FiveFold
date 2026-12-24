from django.contrib import admin

from apps.notifications.models import EmailDelivery, Notification, NotificationPreference


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("event_type", "recipient", "title", "read_at", "created_at")
    list_filter = ("event_type", "read_at")
    search_fields = ("title", "recipient__email")


@admin.register(EmailDelivery)
class EmailDeliveryAdmin(admin.ModelAdmin):
    list_display = (
        "template_key",
        "recipient_email",
        "status",
        "attempt_count",
        "sent_at",
        "created_at",
    )
    list_filter = ("status", "template_key")
    search_fields = ("recipient_email", "event_key")
    readonly_fields = ("event_key", "created_at", "updated_at")


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "event_type", "in_app_enabled", "email_enabled")
    list_filter = ("event_type",)
    search_fields = ("user__email", "event_type")
