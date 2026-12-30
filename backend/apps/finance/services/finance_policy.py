"""Shared finance authorization, currency, and distributable-pool rules.

The team has not agreed an automatic member-share formula yet, so the
distributable pool is the project's approved budget amount. This keeps the
allocation guard explicit and easy to replace once the policy is decided.
"""

from decimal import Decimal, InvalidOperation

from django.conf import settings

from apps.accounts.models import User
from apps.finance.models import Expense, MemberAllocation, Payment, ProjectBudget
from apps.projects.models import Project
from common.exceptions import DomainError, NotFoundError, PermissionDeniedError

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)
ZERO = Decimal("0.00")
CENT = Decimal("0.01")
MAX_MONEY = Decimal("999999999999.99")
MAX_PERCENTAGE = Decimal("100.00")


def assert_finance_admin(actor: User | None, action: str = "access finance records") -> None:
    if actor is None or not actor.is_active or actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(f"Only an Administrator or Co-Administrator can {action}.")


def normalize_currency(value: str | None, default: str | None = None) -> str:
    currency = (value or default or settings.DEFAULT_CURRENCY or "PHP").strip().upper()
    if len(currency) != 3 or not currency.isalpha():
        raise DomainError("Currency must be a three-letter code.")
    return currency


def parse_money(value: object, label: str) -> Decimal:
    if value is None or (isinstance(value, str) and not value.strip()):
        raise DomainError(f"{label} is required.")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise DomainError(f"{label} must be a valid amount.") from None
    if not amount.is_finite():
        raise DomainError(f"{label} must be a valid amount.")
    if amount <= ZERO:
        raise DomainError(f"{label} must be greater than zero.")
    if amount > MAX_MONEY:
        raise DomainError(f"{label} is too large.")
    if amount != amount.quantize(CENT):
        raise DomainError(f"{label} can have at most two decimal places.")
    return amount.quantize(CENT)


def parse_percentage(value: object, label: str = "Percentage") -> Decimal:
    if value is None or (isinstance(value, str) and not value.strip()):
        raise DomainError(f"{label} is required.")
    try:
        percentage = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise DomainError(f"{label} must be a valid percentage.") from None
    if not percentage.is_finite():
        raise DomainError(f"{label} must be a valid percentage.")
    if percentage <= ZERO or percentage > MAX_PERCENTAGE:
        raise DomainError(f"{label} must be greater than 0 and at most 100.")
    if percentage != percentage.quantize(CENT):
        raise DomainError(f"{label} can have at most two decimal places.")
    return percentage.quantize(CENT)


def money(value: Decimal | str | None) -> str:
    if value is None:
        return "0.00"
    return str(Decimal(value).quantize(CENT))


def get_project_for_finance(project_id: object, *, lock: bool = False) -> Project:
    queryset = Project.objects.select_related("client")
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    project = queryset.filter(pk=project_id).first()
    if project is None:
        raise NotFoundError("Project not found.")
    return project


def existing_project_currency(project: Project) -> str | None:
    """Return the currency already used by this project's finance records."""
    budget = ProjectBudget.objects.filter(project=project).only("currency").first()
    if budget is not None:
        return budget.currency
    for model in (Expense, Payment, MemberAllocation):
        row = model.objects.filter(project=project).only("currency").first()
        if row is not None:
            return row.currency
    return None


def project_finance_currency(project: Project) -> str:
    return existing_project_currency(project) or normalize_currency(None)


def resolve_project_currency(project: Project, requested: str | None = None) -> str:
    """Resolve the currency for a record and enforce one currency per project."""
    existing = existing_project_currency(project)
    if existing is None:
        return normalize_currency(requested)
    currency = normalize_currency(requested, default=existing)
    if currency != existing:
        raise DomainError(f"All finance records for this project must use {existing}.")
    return existing


def get_distributable_pool(project: Project) -> Decimal:
    budget = ProjectBudget.objects.filter(project=project).only("approved_amount").first()
    return budget.approved_amount if budget is not None else ZERO
