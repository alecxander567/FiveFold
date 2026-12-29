"""Member allocation proposal, approval, payment, and cancellation services."""

from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Sum
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.services import record_audit_event
from apps.finance.models import MemberAllocation, ProjectBudget
from apps.finance.services.budget_service import require_approved_budget_for_allocation
from apps.finance.services.finance_policy import (
    ZERO,
    assert_finance_admin,
    get_project_for_finance,
    money,
    parse_money,
    parse_percentage,
    resolve_project_currency,
)
from apps.projects.services.project_service import user_is_approved_member
from common.exceptions import DomainError, NotFoundError

ALLOCATION_EDITABLE_STATUSES = (MemberAllocation.Status.PROPOSED,)
ACTIVE_ALLOCATION_STATUSES = (
    MemberAllocation.Status.APPROVED,
    MemberAllocation.Status.PAID,
)
ALLOCATION_CANCELLABLE_STATUSES = (
    MemberAllocation.Status.PROPOSED,
    MemberAllocation.Status.APPROVED,
)


def get_allocation(allocation_id: object) -> MemberAllocation:
    allocation = (
        MemberAllocation.objects.select_related(
            "project",
            "user",
            "created_by",
            "approved_by",
            "exception_approved_by",
        )
        .filter(pk=allocation_id)
        .first()
    )
    if allocation is None:
        raise NotFoundError("Member allocation not found.")
    return allocation


def _normalize_basis(
    basis: str | None,
    basis_value: Any,
    allocated_amount: Any,
) -> tuple[str, Decimal, Decimal]:
    if basis not in MemberAllocation.Basis.values:
        raise DomainError("Allocation basis must be fixed or percentage.")
    amount = parse_money(allocated_amount, "Allocated amount")
    if basis == MemberAllocation.Basis.FIXED:
        if basis_value is None or (isinstance(basis_value, str) and not basis_value.strip()):
            fixed_value = amount
        else:
            fixed_value = parse_money(basis_value, "Basis value")
            if fixed_value != amount:
                raise DomainError(
                    "For a fixed allocation, the basis value must equal the allocated amount."
                )
    else:
        fixed_value = parse_percentage(basis_value, "Percentage basis value")
    return basis, fixed_value, amount


def _snapshot(allocation: MemberAllocation) -> dict[str, Any]:
    return {
        "project_id": str(allocation.project_id),
        "user_id": str(allocation.user_id),
        "basis": allocation.basis,
        "basis_value": money(allocation.basis_value),
        "allocated_amount": money(allocation.allocated_amount),
        "currency": allocation.currency,
        "status": allocation.status,
        "exception_approved": allocation.exception_approved,
    }


def create_allocation(
    *,
    actor: User,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> MemberAllocation:
    assert_finance_admin(actor, "manage member allocations")
    project_data = data.get("project")
    if project_data is None:
        raise DomainError("A project is required for a member allocation.")
    member = data.get("user")
    if member is None:
        raise DomainError("A team member is required for a member allocation.")
    if not user_is_approved_member(member):
        raise DomainError("Allocations can only be assigned to an active approved team member.")
    basis, basis_value, allocated_amount = _normalize_basis(
        data.get("basis"),
        data.get("basis_value"),
        data.get("allocated_amount"),
    )
    description = (data.get("description") or "").strip()

    with transaction.atomic():
        project = get_project_for_finance(project_data.id)
        currency = resolve_project_currency(project, data.get("currency"))
        allocation = MemberAllocation.objects.create(
            project=project,
            user=member,
            basis=basis,
            basis_value=basis_value,
            allocated_amount=allocated_amount,
            currency=currency,
            description=description,
            status=MemberAllocation.Status.PROPOSED,
            created_by=actor,
        )
        record_audit_event(
            action="finance.allocation_proposed",
            target_type="finance_member_allocation",
            target_id=allocation.id,
            actor=actor,
            after=_snapshot(allocation),
            request=request,
        )
    return get_allocation(allocation.id)


def update_allocation(
    *,
    actor: User,
    allocation_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> MemberAllocation:
    assert_finance_admin(actor, "manage member allocations")
    with transaction.atomic():
        allocation = (
            MemberAllocation.objects.select_for_update(of=("self",))
            .select_related("project", "user")
            .filter(pk=allocation_id)
            .first()
        )
        if allocation is None:
            raise NotFoundError("Member allocation not found.")
        if allocation.status not in ALLOCATION_EDITABLE_STATUSES:
            raise DomainError("Only proposed allocations can be edited.")
        basis = data.get("basis", allocation.basis)
        if "basis_value" in data:
            basis_value = data.get("basis_value")
        elif basis == MemberAllocation.Basis.FIXED:
            basis_value = None
        else:
            basis_value = (
                allocation.basis_value
                if allocation.basis == MemberAllocation.Basis.PERCENTAGE
                else None
            )
        allocated_amount = data.get("allocated_amount", allocation.allocated_amount)
        new_basis, new_basis_value, new_amount = _normalize_basis(
            basis,
            basis_value,
            allocated_amount,
        )
        description = (
            (data.get("description") or "").strip()
            if "description" in data
            else allocation.description
        )
        changed: dict[str, Any] = {}
        if new_basis != allocation.basis:
            changed["basis"] = new_basis
        if new_basis_value != allocation.basis_value:
            changed["basis_value"] = new_basis_value
        if new_amount != allocation.allocated_amount:
            changed["allocated_amount"] = new_amount
        if description != allocation.description:
            changed["description"] = description
        if not changed:
            return get_allocation(allocation.id)

        before = _snapshot(allocation)
        for field, value in changed.items():
            setattr(allocation, field, value)
        allocation.save(update_fields=[*changed.keys(), "updated_at"])
        record_audit_event(
            action="finance.allocation_updated",
            target_type="finance_member_allocation",
            target_id=allocation.id,
            actor=actor,
            before=before,
            after={"changed_fields": sorted(changed.keys()), **_snapshot(allocation)},
            request=request,
        )
    return get_allocation(allocation.id)


def approve_allocation(
    *,
    actor: User,
    allocation_id: object,
    allow_over_allocation: bool = False,
    exception_reason: str = "",
    request: HttpRequest | None = None,
) -> MemberAllocation:
    """Approve a proposed allocation, enforcing the distributable pool.

    Allocations above the approved project budget require an explicit
    authorized exception with a recorded reason.
    """
    assert_finance_admin(actor, "approve member allocations")
    reason = (exception_reason or "").strip()
    with transaction.atomic():
        allocation = (
            MemberAllocation.objects.select_for_update(of=("self",))
            .select_related("project", "user")
            .filter(pk=allocation_id)
            .first()
        )
        if allocation is None:
            raise NotFoundError("Member allocation not found.")
        if allocation.status != MemberAllocation.Status.PROPOSED:
            raise DomainError("Only proposed allocations can be approved.")
        project = get_project_for_finance(allocation.project_id, lock=True)
        require_approved_budget_for_allocation(project)
        budget = ProjectBudget.objects.filter(project=project).first()
        pool = budget.approved_amount if budget is not None else ZERO
        other_allocations = MemberAllocation.objects.filter(
            project=project,
            status__in=ACTIVE_ALLOCATION_STATUSES,
        ).exclude(pk=allocation.pk)
        committed = other_allocations.aggregate(total=Sum("allocated_amount"))["total"] or ZERO
        remaining = pool - committed
        now = timezone.now()

        if allocation.basis == MemberAllocation.Basis.PERCENTAGE:
            other_percentage = (
                other_allocations.filter(basis=MemberAllocation.Basis.PERCENTAGE).aggregate(
                    total=Sum("basis_value")
                )["total"]
                or ZERO
            )
            if other_percentage + allocation.basis_value > parse_percentage(100):
                raise DomainError("Approved percentage allocations cannot exceed 100%.")

        if allocation.allocated_amount > remaining:
            if not allow_over_allocation:
                raise DomainError(
                    "This allocation exceeds the distributable pool. Remaining pool is "
                    f"{money(remaining if remaining > ZERO else ZERO)} {allocation.currency}. "
                    "Record an authorized exception to approve it."
                )
            if not reason:
                raise DomainError(
                    "An exception reason is required to approve an allocation above "
                    "the distributable pool."
                )
            allocation.exception_approved = True
            allocation.exception_reason = reason
            allocation.exception_approved_by = actor
            allocation.exception_approved_at = now

        allocation.status = MemberAllocation.Status.APPROVED
        allocation.approved_by = actor
        allocation.approved_at = now
        allocation.save(
            update_fields=[
                "status",
                "approved_by",
                "approved_at",
                "exception_approved",
                "exception_reason",
                "exception_approved_by",
                "exception_approved_at",
                "updated_at",
            ]
        )
        record_audit_event(
            action=(
                "finance.allocation_approved_with_exception"
                if allocation.exception_approved
                else "finance.allocation_approved"
            ),
            target_type="finance_member_allocation",
            target_id=allocation.id,
            actor=actor,
            before={"status": MemberAllocation.Status.PROPOSED},
            after={
                **_snapshot(allocation),
                "distributable_pool": money(pool),
                "exception_reason": allocation.exception_reason,
            },
            request=request,
        )
    return get_allocation(allocation.id)


def mark_allocation_paid(
    *,
    actor: User,
    allocation_id: object,
    request: HttpRequest | None = None,
) -> MemberAllocation:
    assert_finance_admin(actor, "update member allocations")
    with transaction.atomic():
        allocation = (
            MemberAllocation.objects.select_for_update(of=("self",))
            .select_related("project", "user")
            .filter(pk=allocation_id)
            .first()
        )
        if allocation is None:
            raise NotFoundError("Member allocation not found.")
        if allocation.status != MemberAllocation.Status.APPROVED:
            raise DomainError("Only approved allocations can be marked as paid.")
        allocation.status = MemberAllocation.Status.PAID
        allocation.save(update_fields=["status", "updated_at"])
        record_audit_event(
            action="finance.allocation_marked_paid",
            target_type="finance_member_allocation",
            target_id=allocation.id,
            actor=actor,
            before={"status": MemberAllocation.Status.APPROVED},
            after=_snapshot(allocation),
            request=request,
        )
    return get_allocation(allocation.id)


def cancel_allocation(
    *,
    actor: User,
    allocation_id: object,
    reason: str = "",
    request: HttpRequest | None = None,
) -> MemberAllocation:
    assert_finance_admin(actor, "cancel member allocations")
    with transaction.atomic():
        allocation = (
            MemberAllocation.objects.select_for_update(of=("self",))
            .select_related("project", "user")
            .filter(pk=allocation_id)
            .first()
        )
        if allocation is None:
            raise NotFoundError("Member allocation not found.")
        if allocation.status not in ALLOCATION_CANCELLABLE_STATUSES:
            raise DomainError("Only proposed or approved allocations can be cancelled.")
        previous = allocation.status
        allocation.status = MemberAllocation.Status.CANCELLED
        allocation.save(update_fields=["status", "updated_at"])
        record_audit_event(
            action="finance.allocation_cancelled",
            target_type="finance_member_allocation",
            target_id=allocation.id,
            actor=actor,
            before={"status": previous},
            after={
                **_snapshot(allocation),
                "reason": (reason or "").strip(),
            },
            request=request,
        )
    return get_allocation(allocation.id)
