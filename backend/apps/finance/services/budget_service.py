"""Project budget services with immutable revision history."""

from typing import Any

from django.db import transaction
from django.db.models import Max
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.services import record_audit_event
from apps.finance.models import BudgetRevision, ProjectBudget
from apps.finance.services.finance_policy import (
    assert_finance_admin,
    get_project_for_finance,
    money,
    parse_money,
    resolve_project_currency,
)
from common.exceptions import DomainError, NotFoundError


def get_project_budget(project_id: object) -> ProjectBudget:
    budget = (
        ProjectBudget.objects.select_related("project", "approved_by")
        .prefetch_related("revisions__created_by")
        .filter(project_id=project_id)
        .first()
    )
    if budget is None:
        raise NotFoundError("Project budget not found.")
    return budget


def set_project_budget(
    *,
    actor: User,
    project_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> ProjectBudget:
    """Create or revise the project budget and append an immutable revision."""
    assert_finance_admin(actor, "manage project budgets")
    amount = parse_money(data.get("approved_amount"), "Approved budget amount")
    notes = (data.get("notes") or "").strip()

    with transaction.atomic():
        project = get_project_for_finance(project_id, lock=True)
        currency = resolve_project_currency(project, data.get("currency"))
        budget = (
            ProjectBudget.objects.select_for_update(of=("self",)).filter(project=project).first()
        )
        now = timezone.now()
        if budget is None:
            budget = ProjectBudget.objects.create(
                project=project,
                approved_amount=amount,
                currency=currency,
                notes=notes,
                approved_by=actor,
                approved_at=now,
            )
            revision_number = 1
            previous_amount = None
            action = "finance.budget_created"
            before = None
        else:
            if (
                budget.approved_amount == amount
                and budget.currency == currency
                and budget.notes == notes
            ):
                return get_project_budget(project.id)
            before = {
                "approved_amount": money(budget.approved_amount),
                "currency": budget.currency,
            }
            revision_number = (
                BudgetRevision.objects.filter(budget=budget).aggregate(
                    latest=Max("revision_number")
                )["latest"]
                or 0
            ) + 1
            previous_amount = budget.approved_amount
            budget.approved_amount = amount
            budget.currency = currency
            budget.notes = notes
            budget.approved_by = actor
            budget.approved_at = now
            budget.save(
                update_fields=[
                    "approved_amount",
                    "currency",
                    "notes",
                    "approved_by",
                    "approved_at",
                    "updated_at",
                ]
            )
            action = "finance.budget_revised"

        BudgetRevision.objects.create(
            budget=budget,
            revision_number=revision_number,
            previous_amount=previous_amount,
            new_amount=amount,
            currency=currency,
            notes=notes,
            created_by=actor,
        )
        record_audit_event(
            action=action,
            target_type="finance_project_budget",
            target_id=budget.id,
            actor=actor,
            before=before,
            after={
                "project_id": str(project.id),
                "approved_amount": money(amount),
                "currency": currency,
                "revision_number": revision_number,
            },
            request=request,
        )
    return get_project_budget(project.id)


def require_approved_budget_for_allocation(project) -> None:
    """Raise when a project has no approved budget for allocation checks."""
    if not ProjectBudget.objects.filter(project=project).exists():
        raise DomainError("Set an approved project budget before approving member allocations.")
