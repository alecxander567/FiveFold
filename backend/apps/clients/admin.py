from django.contrib import admin

from .models import Client, ClientActivity, ClientContact, ClientNote


class ClientContactInline(admin.TabularInline):
    model = ClientContact
    extra = 0


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = (
        "display_name",
        "client_type",
        "service_type",
        "status",
        "primary_email",
        "primary_phone",
        "created_at",
    )
    list_filter = ("status", "client_type", "service_type")
    search_fields = ("name", "organization_name", "primary_email", "primary_phone", "industry")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = [ClientContactInline]


@admin.register(ClientContact)
class ClientContactAdmin(admin.ModelAdmin):
    list_display = ("name", "client", "role", "email", "is_primary")
    list_filter = ("is_primary",)
    search_fields = ("name", "email", "phone", "client__name")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(ClientNote)
class ClientNoteAdmin(admin.ModelAdmin):
    list_display = ("client", "author", "visibility", "created_at")
    list_filter = ("visibility",)
    search_fields = ("client__name", "body")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(ClientActivity)
class ClientActivityAdmin(admin.ModelAdmin):
    list_display = ("client", "action", "actor", "created_at")
    list_filter = ("action",)
    search_fields = ("client__name", "summary")
    readonly_fields = ("id", "client", "actor", "action", "summary", "metadata", "created_at")

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False
