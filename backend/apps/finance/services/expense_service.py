"""Expense recording and review services."""

from typing import Any

from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.services import record_audit_event
from apps.finance.models import Expense, ExpenseCategory
from apps.finance.services.finance_policy import (
    assert_finance_admin,
    money,
    normalize_currency,
    parse_money,
    resolve_project_currency,
)
from common.exceptions import DomainError, NotFoundError

EXPENSE_EDITABLE_STATUSES = (Expense.Status.DRAFT,)
EXPENSE_ACTIONABLE_DRAFT_STATUSES = (Expense.Status.DRAFT,)
EXPENSE_VOIDABLE_STATUSES = (Expense.Status.DRAFT, Expense.Status.APPROVED)


def get_expense(expense_id: object) -> Expense:
    expense = (
        Expense.objects.select_related(
            "project",
            "category",
            "recorded_by",
            "reviewed_by",
        )
        .filter(pk=expense_id)
        .first()
    )
    if expense is None:
        raise NotFoundError("Expense not found.")
    return expense


def _validate_category(category: ExpenseCategory | None) -> ExpenseCategory:
    if category is None:
        raise DomainError("An expense category is required.")
    if not category.is_active:
        raise DomainError("The selected expense category is inactive.")
    return category


def _clean_description(value: Any) -> str:
    description = (value or "").strip()
    if not description:
        raise DomainError("Expense description is required.")
    return description


def _snapshot(expense: Expense) -> dict[str, Any]:
    return {
        "amount": money(expense.amount),
        "currency": expense.currency,
        "category_id": str(expense.category_id),
        "project_id": str(expense.project_id) if expense.project_id else None,
    }


def create_expense(
    *,
    actor: User,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> Expense:
    assert_finance_admin(actor, "manage expenses")
    project = data.get("project")
    category = _validate_category(data.get("category"))
    description = _clean_description(data.get("description"))
    amount = parse_money(data.get("amount"), "Expense amount")
    if project is not None:
        currency = resolve_project_currency(project, data.get("currency"))
    else:
        currency = normalize_currency(data.get("currency"))
    incurred_on = data.get("incurred_on") or timezone.localdate()
    vendor = (data.get("vendor") or "").strip()[:200]
    reference = (data.get("reference") or "").strip()[:120]

    with transaction.atomic():
        expense = Expense.objects.create(
            project=project,
            category=category,
            description=description,
            amount=amount,
            currency=currency,
            incurred_on=incurred_on,
            vendor=vendor,
            reference=reference,
            status=Expense.Status.DRAFT,
            recorded_by=actor,
        )
        record_audit_event(
            action="finance.expense_created",
            target_type="finance_expense",
            target_id=expense.id,
            actor=actor,
            after=_snapshot(expense),
            request=request,
        )
    return get_expense(expense.id)


def update_expense(
    *,
    actor: User,
    expense_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> Expense:
    assert_finance_admin(actor, "manage expenses")
    changed: dict[str, Any] = {}
    with transaction.atomic():
        expense = (
            Expense.objects.select_for_update(of=("self",))
            .select_related("project", "category")
            .filter(pk=expense_id)
            .first()
        )
        if expense is None:
            raise NotFoundError("Expense not found.")
        if expense.status not in EXPENSE_EDITABLE_STATUSES:
            raise DomainError("Only draft expenses can be edited. Void and add a new record.")
        if "category" in data:
            category = _validate_category(data["category"])
            if category.id != expense.category_id:
                changed["category"] = category
        if "description" in data:
            description = _clean_description(data["description"])
            if description != expense.description:
                changed["description"] = description
        if "amount" in data:
            amount = parse_money(data["amount"], "Expense amount")
            if amount != expense.amount:
                changed["amount"] = amount
        if "currency" in data:
            if expense.project is not None:
                currency = resolve_project_currency(expense.project, data.get("currency"))
            else:
                currency = normalize_currency(data.get("currency"), default=expense.currency)
            if currency != expense.currency:
                changed["currency"] = currency
        if "incurred_on" in data and data["incurred_on"] is not None:
            if data["incurred_on"] != expense.incurred_on:
                changed["incurred_on"] = data["incurred_on"]
        if "vendor" in data:
            vendor = (data.get("vendor") or "").strip()[:200]
            if vendor != expense.vendor:
                changed["vendor"] = vendor
        if "reference" in data:
            reference = (data.get("reference") or "").strip()[:120]
            if reference != expense.reference:
                changed["reference"] = reference
        if not changed:
            return get_expense(expense.id)

        before = _snapshot(expense)
        for field, value in changed.items():
            setattr(expense, field, value)
        expense.save(update_fields=[*changed.keys(), "updated_at"])
        record_audit_event(
            action="finance.expense_updated",
            target_type="finance_expense",
            target_id=expense.id,
            actor=actor,
            before=before,
            after={
                "changed_fields": sorted(changed.keys()),
                **_snapshot(expense),
            },
            request=request,
        )
    return get_expense(expense.id)


def _lock_expense(expense_id: object) -> Expense:
    expense = (
        Expense.objects.select_for_update(of=("self",))
        .select_related("project", "category")
        .filter(pk=expense_id)
        .first()
    )
    if expense is None:
        raise NotFoundError("Expense not found.")
    return expense


def approve_expense(
    *,
    actor: User,
    expense_id: object,
    request: HttpRequest | None = None,
) -> Expense:
    assert_finance_admin(actor, "review expenses")
    with transaction.atomic():
        expense = _lock_expense(expense_id)
        if expense.status != Expense.Status.DRAFT:
            raise DomainError("Only draft expenses can be approved.")
        expense.status = Expense.Status.APPROVED
        expense.reviewed_by = actor
        expense.reviewed_at = timezone.now()
        expense.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
        record_audit_event(
            action="finance.expense_approved",
            target_type="finance_expense",
            target_id=expense.id,
            actor=actor,
            before={"status": Expense.Status.DRAFT},
            after={"status": expense.status, **_snapshot(expense)},
            request=request,
        )
    return get_expense(expense.id)


def reject_expense(
    *,
    actor: User,
    expense_id: object,
    reason: str = "",
    request: HttpRequest | None = None,
) -> Expense:
    assert_finance_admin(actor, "review expenses")
    with transaction.atomic():
        expense = _lock_expense(expense_id)
        if expense.status != Expense.Status.DRAFT:
            raise DomainError("Only draft expenses can be rejected.")
        expense.status = Expense.Status.REJECTED
        expense.reviewed_by = actor
        expense.reviewed_at = timezone.now()
        expense.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
        record_audit_event(
            action="finance.expense_rejected",
            target_type="finance_expense",
            target_id=expense.id,
            actor=actor,
            before={"status": Expense.Status.DRAFT},
            after={
                "status": expense.status,
                "reason": (reason or "").strip(),
                **_snapshot(expense),
            },
            request=request,
        )
    return get_expense(expense.id)


def void_expense(
    *,
    actor: User,
    expense_id: object,
    reason: str = "",
    request: HttpRequest | None = None,
) -> Expense:
    assert_finance_admin(actor, "void expenses")
    with transaction.atomic():
        expense = _lock_expense(expense_id)
        if expense.status not in EXPENSE_VOIDABLE_STATUSES:
            raise DomainError("Only draft or approved expenses can be voided.")
        previous = expense.status
        expense.status = Expense.Status.VOIDED
        expense.reviewed_by = actor
        expense.reviewed_at = timezone.now()
        expense.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
        record_audit_event(
            action="finance.expense_voided",
            target_type="finance_expense",
            target_id=expense.id,
            actor=actor,
            before={"status": previous},
            after={
                "status": expense.status,
                "reason": (reason or "").strip(),
                **_snapshot(expense),
            },
            request=request,
        )
    return get_expense(expense.id)


__all__ = [
    "approve_expense",
    "create_expense",
    "get_expense",
    "reject_expense",
    "update_expense",
    "void_expense",
]
