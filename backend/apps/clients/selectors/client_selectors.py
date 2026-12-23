"""Client query composition: filtering, search, ordering, and prefetching."""

from django.db.models import Count, Q, QuerySet

from apps.clients.models import Client, ClientActivity, ClientContact, ClientNote

CLIENT_ORDERING_FIELDS = {
    "name",
    "-name",
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "status",
    "-status",
}
DEFAULT_ORDERING = "-created_at"


def apply_ordering(queryset: QuerySet[Client], ordering: str | None) -> QuerySet[Client]:
    field = ordering if ordering in CLIENT_ORDERING_FIELDS else DEFAULT_ORDERING
    return queryset.order_by(field)


def get_clients_queryset(
    *,
    status: str | None = None,
    client_type: str | None = None,
    service_type: str | None = None,
    search: str | None = None,
    ordering: str | None = None,
) -> QuerySet[Client]:
    """List clients with a stable query count.

    Related creator is joined and contacts are counted in the same query, so
    the number of SQL queries does not grow with the number of results.
    """
    queryset = (
        Client.objects.select_related("created_by")
        .annotate(contact_count=Count("contacts", distinct=True))
        .all()
    )
    if status:
        queryset = queryset.filter(status=status)
    if client_type:
        queryset = queryset.filter(client_type=client_type)
    if service_type:
        queryset = queryset.filter(service_type=service_type)
    if search:
        queryset = queryset.filter(
            Q(name__icontains=search)
            | Q(organization_name__icontains=search)
            | Q(primary_email__icontains=search)
            | Q(primary_phone__icontains=search)
            | Q(industry__icontains=search)
            | Q(contacts__name__icontains=search)
            | Q(contacts__email__icontains=search)
        ).distinct()
    return apply_ordering(queryset, ordering)


def get_client_detail_queryset() -> QuerySet[Client]:
    return Client.objects.select_related("created_by").prefetch_related("contacts")


def get_contacts_queryset(*, client_id: object) -> QuerySet[ClientContact]:
    return ClientContact.objects.filter(client_id=client_id).order_by("-is_primary", "name")


def get_notes_queryset(*, client_id: object) -> QuerySet[ClientNote]:
    return (
        ClientNote.objects.select_related("author")
        .filter(client_id=client_id)
        .order_by("-created_at")
    )


def get_activity_queryset(*, client_id: object) -> QuerySet[ClientActivity]:
    return (
        ClientActivity.objects.select_related("actor")
        .filter(client_id=client_id)
        .order_by("-created_at")
    )
