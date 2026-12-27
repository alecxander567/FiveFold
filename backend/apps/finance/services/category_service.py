"""Expense category services."""

import re
from typing import Any

from django.db import transaction
from django.http import HttpRequest

from apps.accounts.models import User
from apps.audit.services import record_audit_event
from apps.finance.models import ExpenseCategory
from apps.finance.services.finance_policy import assert_finance_admin
from common.exceptions import ConflictError, DomainError, NotFoundError

CATEGORY_CODE_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def get_expense_category(category_id: object) -> ExpenseCategory:
    category = ExpenseCategory.objects.filter(pk=category_id).first()
    if category is None:
        raise NotFoundError("Expense category not found.")
    return category


def create_expense_category(
    *,
    actor: User,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> ExpenseCategory:
    assert_finance_admin(actor, "manage expense categories")
    name = (data.get("name") or "").strip()
    if not name:
        raise DomainError("Category name is required.")
    code = (data.get("code") or "").strip().lower()
    if not code or not CATEGORY_CODE_PATTERN.match(code):
        raise DomainError(
            "Category code is required and may contain lowercase letters, numbers, "
            "underscores, and hyphens."
        )
    if ExpenseCategory.objects.filter(code=code).exists():
        raise ConflictError("An expense category with this code already exists.")
    with transaction.atomic():
        category = ExpenseCategory.objects.create(
            name=name[:120],
            code=code[:50],
            is_active=bool(data.get("is_active", True)),
            is_recurring=bool(data.get("is_recurring", False)),
        )
        record_audit_event(
            action="finance.expense_category_created",
            target_type="finance_expense_category",
            target_id=category.id,
            actor=actor,
            after={"code": category.code, "name": category.name},
            request=request,
        )
    return category


def update_expense_category(
    *,
    actor: User,
    category_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> ExpenseCategory:
    assert_finance_admin(actor, "manage expense categories")
    category = get_expense_category(category_id)
    changed: dict[str, Any] = {}
    if "name" in data:
        name = (data.get("name") or "").strip()
        if not name:
            raise DomainError("Category name is required.")
        if name[:120] != category.name:
            changed["name"] = name[:120]
    if "is_active" in data and bool(data["is_active"]) != category.is_active:
        changed["is_active"] = bool(data["is_active"])
    if "is_recurring" in data and bool(data["is_recurring"]) != category.is_recurring:
        changed["is_recurring"] = bool(data["is_recurring"])
    if not changed:
        return category
    before = {key: getattr(category, key) for key in changed}
    with transaction.atomic():
        for field, value in changed.items():
            setattr(category, field, value)
        category.save(update_fields=[*changed.keys(), "updated_at"])
        record_audit_event(
            action="finance.expense_category_updated",
            target_type="finance_expense_category",
            target_id=category.id,
            actor=actor,
            before=before,
            after=changed,
            request=request,
        )
    return category
