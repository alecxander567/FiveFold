"""Finance query composition and project totals."""

import uuid

from django.db.models import Q, QuerySet, Sum

from apps.finance.models import (
    Expense,
    ExpenseCategory,
    MemberAllocation,
    Payment,
    ProjectBudget,
)
from apps.finance.services.finance_policy import (
    ZERO,
    money,
    project_finance_currency,
)

EXPENSE_ORDERING_FIELDS = {
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "incurred_on",
    "-incurred_on",
    "amount",
    "-amount",
    "status",
    "-status",
}
PAYMENT_ORDERING_FIELDS = {
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "received_on",
    "-received_on",
    "amount",
    "-amount",
    "status",
    "-status",
}
ALLOCATION_ORDERING_FIELDS = {
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "allocated_amount",
    "-allocated_amount",
    "status",
    "-status",
}


def _valid_uuid(value: object) -> bool:
    try:
        uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return False
    return True


def get_expense_categories_queryset(*, is_active: bool | None = None) -> QuerySet[ExpenseCategory]:
    queryset = ExpenseCategory.objects.all()
    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)
    return queryset.order_by("name")


def get_expenses_queryset(
    *,
    project_id: object | None = None,
    category_id: object | None = None,
    status: str | None = None,
    search: str | None = None,
    ordering: str | None = None,
) -> QuerySet[Expense]:
    queryset = Expense.objects.select_related(
        "project",
        "category",
        "recorded_by",
        "reviewed_by",
    )
    if project_id:
        if not _valid_uuid(project_id):
            return queryset.none()
        queryset = queryset.filter(project_id=project_id)
    if category_id:
        if not _valid_uuid(category_id):
            return queryset.none()
        queryset = queryset.filter(category_id=category_id)
    if status:
        queryset = queryset.filter(status=status)
    if search:
        queryset = queryset.filter(
            Q(description__icontains=search)
            | Q(vendor__icontains=search)
            | Q(reference__icontains=search)
        )
    if ordering and ordering in EXPENSE_ORDERING_FIELDS:
        return queryset.order_by(ordering)
    return queryset.order_by("-incurred_on", "-created_at")


def get_payments_queryset(
    *,
    project_id: object | None = None,
    client_id: object | None = None,
    status: str | None = None,
    search: str | None = None,
    ordering: str | None = None,
) -> QuerySet[Payment]:
    queryset = Payment.objects.select_related("project", "client", "recorded_by")
    if project_id:
        if not _valid_uuid(project_id):
            return queryset.none()
        queryset = queryset.filter(project_id=project_id)
    if client_id:
        if not _valid_uuid(client_id):
            return queryset.none()
        queryset = queryset.filter(client_id=client_id)
    if status:
        queryset = queryset.filter(status=status)
    if search:
        queryset = queryset.filter(
            Q(reference__icontains=search)
            | Q(method__icontains=search)
            | Q(project__name__icontains=search)
            | Q(client__name__icontains=search)
        )
    if ordering and ordering in PAYMENT_ORDERING_FIELDS:
        return queryset.order_by(ordering)
    return queryset.order_by("-created_at")


def get_allocations_queryset(
    *,
    project_id: object | None = None,
    user_id: object | None = None,
    status: str | None = None,
    search: str | None = None,
    ordering: str | None = None,
) -> QuerySet[MemberAllocation]:
    queryset = MemberAllocation.objects.select_related(
        "project",
        "user",
        "created_by",
        "approved_by",
        "exception_approved_by",
    )
    if project_id:
        if not _valid_uuid(project_id):
            return queryset.none()
        queryset = queryset.filter(project_id=project_id)
    if user_id:
        if not _valid_uuid(user_id):
            return queryset.none()
        queryset = queryset.filter(user_id=user_id)
    if status:
        queryset = queryset.filter(status=status)
    if search:
        queryset = queryset.filter(
            Q(description__icontains=search)
            | Q(project__name__icontains=search)
            | Q(user__email__icontains=search)
        )
    if ordering and ordering in ALLOCATION_ORDERING_FIELDS:
        return queryset.order_by(ordering)
    return queryset.order_by("-created_at")


def _sum_by_status(queryset: QuerySet, field: str, choices) -> dict[str, str]:
    totals = {value: ZERO for value, _ in choices}
    rows = queryset.values("status").annotate(total=Sum(field))
    for row in rows:
        totals[row["status"]] = row["total"] or ZERO
    return {status: money(amount) for status, amount in totals.items()}


def get_project_finance_totals(project) -> dict:
    """Calculate consistent project totals without floating point values."""
    budget = ProjectBudget.objects.filter(project=project).first()
    pool = budget.approved_amount if budget is not None else ZERO
    expenses_by_status = _sum_by_status(
        Expense.objects.filter(project=project),
        "amount",
        Expense.Status.choices,
    )
    payments_by_status = _sum_by_status(
        Payment.objects.filter(project=project),
        "amount",
        Payment.Status.choices,
    )
    allocations_by_status = _sum_by_status(
        MemberAllocation.objects.filter(project=project),
        "allocated_amount",
        MemberAllocation.Status.choices,
    )
    committed = (
        MemberAllocation.objects.filter(
            project=project,
            status__in=(
                MemberAllocation.Status.APPROVED,
                MemberAllocation.Status.PAID,
            ),
        ).aggregate(total=Sum("allocated_amount"))["total"]
        or ZERO
    )
    received = (
        Payment.objects.filter(project=project, status=Payment.Status.RECEIVED).aggregate(
            total=Sum("amount")
        )["total"]
        or ZERO
    )
    approved_percentage = (
        MemberAllocation.objects.filter(
            project=project,
            basis=MemberAllocation.Basis.PERCENTAGE,
            status__in=(
                MemberAllocation.Status.APPROVED,
                MemberAllocation.Status.PAID,
            ),
        ).aggregate(total=Sum("basis_value"))["total"]
        or ZERO
    )
    outstanding = pool - received
    if outstanding < ZERO:
        outstanding = ZERO
    remaining_pool = pool - committed
    if remaining_pool < ZERO:
        remaining_pool = ZERO
    return {
        "currency": budget.currency if budget is not None else project_finance_currency(project),
        "budget": budget,
        "distributable_pool": money(pool),
        "expenses_by_status": expenses_by_status,
        "approved_expenses_total": expenses_by_status[Expense.Status.APPROVED],
        "payments_by_status": payments_by_status,
        "received_payments_total": money(received),
        "outstanding_balance": money(outstanding),
        "allocations_by_status": allocations_by_status,
        "committed_allocations_total": money(committed),
        "approved_percentage": money(approved_percentage),
        "remaining_pool": money(remaining_pool),
    }
