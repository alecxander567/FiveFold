from datetime import date
from decimal import Decimal

import pytest
from django.conf import settings

from apps.audit.models import AuditEvent
from apps.finance.models import (
    BudgetRevision,
    Expense,
    ExpenseCategory,
    MemberAllocation,
    Payment,
    ProjectBudget,
)
from apps.finance.selectors.finance_selectors import get_project_finance_totals
from apps.finance.services.allocation_service import (
    approve_allocation,
    cancel_allocation,
    create_allocation,
    mark_allocation_paid,
    update_allocation,
)
from apps.finance.services.budget_service import set_project_budget
from apps.finance.services.category_service import (
    create_expense_category,
    update_expense_category,
)
from apps.finance.services.expense_service import (
    approve_expense,
    create_expense,
    reject_expense,
    update_expense,
    void_expense,
)
from apps.finance.services.payment_service import (
    change_payment_status,
    create_payment,
    update_payment,
)
from common.exceptions import ConflictError, DomainError, PermissionDeniedError

pytestmark = pytest.mark.django_db


# --- Budget -------------------------------------------------------------------------


def test_set_budget_creates_revision_and_audit(admin_user, project):
    budget = set_project_budget(
        actor=admin_user,
        project_id=project.id,
        data={"approved_amount": Decimal("5000.00"), "notes": "Signed scope"},
    )
    assert budget.approved_amount == Decimal("5000.00")
    assert budget.currency == settings.DEFAULT_CURRENCY
    assert budget.approved_by_id == admin_user.id
    assert budget.approved_at is not None
    revisions = list(BudgetRevision.objects.filter(budget=budget))
    assert len(revisions) == 1
    assert revisions[0].revision_number == 1
    assert revisions[0].previous_amount is None
    assert revisions[0].new_amount == Decimal("5000.00")
    assert AuditEvent.objects.filter(
        action="finance.budget_created",
        target_type="finance_project_budget",
        target_id=str(budget.id),
    ).exists()


def test_budget_revision_keeps_history_and_audit(admin_user, project):
    set_project_budget(
        actor=admin_user,
        project_id=project.id,
        data={"approved_amount": Decimal("5000.00")},
    )
    budget = set_project_budget(
        actor=admin_user,
        project_id=project.id,
        data={"approved_amount": Decimal("6500.00"), "notes": "Added phase 2"},
    )
    assert budget.approved_amount == Decimal("6500.00")
    revisions = list(budget.revisions.order_by("revision_number"))
    assert [revision.revision_number for revision in revisions] == [1, 2]
    assert revisions[1].previous_amount == Decimal("5000.00")
    assert revisions[1].new_amount == Decimal("6500.00")
    revised_audit = AuditEvent.objects.get(action="finance.budget_revised")
    assert revised_audit.before_json["approved_amount"] == "5000.00"
    assert revised_audit.after_json["approved_amount"] == "6500.00"

    same = set_project_budget(
        actor=admin_user,
        project_id=project.id,
        data={"approved_amount": Decimal("6500.00"), "notes": "Added phase 2"},
    )
    assert same.approved_amount == Decimal("6500.00")
    assert budget.revisions.count() == 2


def test_budget_validation_and_permissions(admin_user, member_user, project):
    with pytest.raises(PermissionDeniedError):
        set_project_budget(
            actor=member_user,
            project_id=project.id,
            data={"approved_amount": Decimal("100.00")},
        )
    for bad_amount in (Decimal("0"), Decimal("-5.00"), Decimal("10.005")):
        with pytest.raises(DomainError):
            set_project_budget(
                actor=admin_user,
                project_id=project.id,
                data={"approved_amount": bad_amount},
            )
    with pytest.raises(DomainError):
        set_project_budget(
            actor=admin_user,
            project_id=project.id,
            data={"approved_amount": Decimal("100.00"), "currency": "PESO"},
        )
    assert ProjectBudget.objects.count() == 0


def test_project_uses_one_currency_for_finance_records(admin_user, project, category):
    set_project_budget(
        actor=admin_user,
        project_id=project.id,
        data={"approved_amount": Decimal("1000.00"), "currency": "USD"},
    )
    with pytest.raises(DomainError):
        create_expense(
            actor=admin_user,
            data={
                "project": project,
                "category": category,
                "description": "Hosting",
                "amount": Decimal("10.00"),
                "currency": "PHP",
            },
        )
    expense = create_expense(
        actor=admin_user,
        data={
            "project": project,
            "category": category,
            "description": "Hosting",
            "amount": Decimal("10.00"),
        },
    )
    assert expense.currency == "USD"


# --- Categories ---------------------------------------------------------------------


def test_default_categories_are_seeded(db):
    codes = set(ExpenseCategory.objects.values_list("code", flat=True))
    assert {"hosting", "domain", "database", "email", "software_subscription", "other"} <= codes
    hosting = ExpenseCategory.objects.get(code="hosting")
    assert hosting.is_recurring is True


def test_category_create_update_audit_and_conflict(admin_user, member_user):
    with pytest.raises(PermissionDeniedError):
        create_expense_category(actor=member_user, data={"name": "Ads", "code": "ads"})
    with pytest.raises(DomainError):
        create_expense_category(actor=admin_user, data={"name": "Ads", "code": "Bad Code!"})
    created = create_expense_category(
        actor=admin_user,
        data={"name": "Ads", "code": "ads", "is_recurring": True},
    )
    assert created.code == "ads"
    with pytest.raises(ConflictError):
        create_expense_category(actor=admin_user, data={"name": "Ads 2", "code": "ads"})
    updated = update_expense_category(
        actor=admin_user,
        category_id=created.id,
        data={"name": "Paid ads", "is_active": False},
    )
    assert updated.name == "Paid ads"
    assert updated.is_active is False
    assert AuditEvent.objects.filter(action="finance.expense_category_updated").exists()


# --- Expenses -----------------------------------------------------------------------


def test_expense_workflow_and_audit(admin_user, project, category):
    expense = create_expense(
        actor=admin_user,
        data={
            "project": project,
            "category": category,
            "description": "Annual hosting",
            "amount": Decimal("120.50"),
            "incurred_on": date(2026, 12, 1),
            "vendor": "Cloud Host",
            "reference": "INV-1",
        },
    )
    assert expense.status == Expense.Status.DRAFT
    assert expense.amount == Decimal("120.50")
    assert expense.currency == settings.DEFAULT_CURRENCY
    assert expense.recorded_by_id == admin_user.id

    updated = update_expense(
        actor=admin_user,
        expense_id=expense.id,
        data={"amount": Decimal("130.50"), "vendor": "Cloud Host Inc"},
    )
    assert updated.amount == Decimal("130.50")

    approved = approve_expense(actor=admin_user, expense_id=expense.id)
    assert approved.status == Expense.Status.APPROVED
    assert approved.reviewed_by_id == admin_user.id
    assert approved.reviewed_at is not None
    with pytest.raises(DomainError):
        update_expense(actor=admin_user, expense_id=expense.id, data={"amount": Decimal("1.00")})
    with pytest.raises(DomainError):
        approve_expense(actor=admin_user, expense_id=expense.id)

    voided = void_expense(actor=admin_user, expense_id=expense.id, reason="Duplicate")
    assert voided.status == Expense.Status.VOIDED
    actions = set(
        AuditEvent.objects.filter(target_type="finance_expense").values_list("action", flat=True)
    )
    assert {
        "finance.expense_created",
        "finance.expense_updated",
        "finance.expense_approved",
        "finance.expense_voided",
    } <= actions


def test_expense_reject_draft(admin_user, project, category):
    expense = create_expense(
        actor=admin_user,
        data={
            "project": project,
            "category": category,
            "description": "Unneeded tool",
            "amount": Decimal("40.00"),
        },
    )
    rejected = reject_expense(actor=admin_user, expense_id=expense.id, reason="Not approved")
    assert rejected.status == Expense.Status.REJECTED
    with pytest.raises(DomainError):
        approve_expense(actor=admin_user, expense_id=expense.id)


def test_expense_validation_and_permissions(admin_user, member_user, project, category):
    with pytest.raises(PermissionDeniedError):
        create_expense(
            actor=member_user,
            data={
                "project": project,
                "category": category,
                "description": "Nope",
                "amount": Decimal("10.00"),
            },
        )
    with pytest.raises(DomainError):
        create_expense(
            actor=admin_user,
            data={
                "project": project,
                "category": category,
                "description": "Zero",
                "amount": Decimal("0.00"),
            },
        )
    with pytest.raises(DomainError):
        create_expense(
            actor=admin_user,
            data={
                "project": project,
                "category": category,
                "description": "   ",
                "amount": Decimal("10.00"),
            },
        )
    inactive = ExpenseCategory.objects.create(name="Old", code="old", is_active=False)
    with pytest.raises(DomainError):
        create_expense(
            actor=admin_user,
            data={
                "project": project,
                "category": inactive,
                "description": "Inactive category",
                "amount": Decimal("10.00"),
            },
        )
    overhead = create_expense(
        actor=admin_user,
        data={
            "category": category,
            "description": "General subscription",
            "amount": Decimal("25.00"),
        },
    )
    assert overhead.project_id is None


# --- Payments -----------------------------------------------------------------------


def test_payment_create_uses_project_client_and_audit(admin_user, project, client_record):
    payment = create_payment(
        actor=admin_user,
        data={
            "project": project,
            "amount": Decimal("500.00"),
            "method": "Bank transfer",
            "reference": "TXN-1",
        },
    )
    assert payment.client_id == client_record.id
    assert payment.status == Payment.Status.PENDING
    assert payment.currency == settings.DEFAULT_CURRENCY
    assert AuditEvent.objects.filter(action="finance.payment_created").exists()


def test_payment_client_must_match_project_client(admin_user, project, other_client):
    with pytest.raises(DomainError):
        create_payment(
            actor=admin_user,
            data={
                "project": project,
                "client": other_client,
                "amount": Decimal("100.00"),
            },
        )


def test_payment_status_workflow(admin_user, project):
    payment = create_payment(
        actor=admin_user,
        data={"project": project, "amount": Decimal("500.00")},
    )
    updated = update_payment(actor=admin_user, payment_id=payment.id, data={"method": "GCash"})
    assert updated.method == "GCash"

    received = change_payment_status(
        actor=admin_user,
        payment_id=payment.id,
        new_status=Payment.Status.RECEIVED,
    )
    assert received.status == Payment.Status.RECEIVED
    assert received.received_on == date.today()
    with pytest.raises(DomainError):
        update_payment(actor=admin_user, payment_id=payment.id, data={"amount": Decimal("10.00")})

    refunded = change_payment_status(
        actor=admin_user,
        payment_id=payment.id,
        new_status=Payment.Status.REFUNDED,
    )
    assert refunded.status == Payment.Status.REFUNDED
    with pytest.raises(DomainError):
        change_payment_status(
            actor=admin_user,
            payment_id=payment.id,
            new_status=Payment.Status.RECEIVED,
        )
    status_audits = AuditEvent.objects.filter(action="finance.payment_status_changed").count()
    assert status_audits == 2


def test_payment_failed_then_voided_and_permissions(admin_user, member_user, project):
    payment = create_payment(
        actor=admin_user,
        data={"project": project, "amount": Decimal("75.00")},
    )
    with pytest.raises(PermissionDeniedError):
        change_payment_status(
            actor=member_user,
            payment_id=payment.id,
            new_status=Payment.Status.RECEIVED,
        )
    failed = change_payment_status(
        actor=admin_user,
        payment_id=payment.id,
        new_status=Payment.Status.FAILED,
    )
    voided = change_payment_status(
        actor=admin_user,
        payment_id=payment.id,
        new_status=Payment.Status.VOIDED,
    )
    assert failed.status == Payment.Status.FAILED
    assert voided.status == Payment.Status.VOIDED


# --- Allocations --------------------------------------------------------------------


def test_fixed_allocation_defaults_and_audit(admin_user, project, member_user):
    allocation = create_allocation(
        actor=admin_user,
        data={
            "project": project,
            "user": member_user,
            "basis": MemberAllocation.Basis.FIXED,
            "allocated_amount": Decimal("1000.00"),
            "description": "Development share",
        },
    )
    assert allocation.basis_value == Decimal("1000.00")
    assert allocation.allocated_amount == Decimal("1000.00")
    assert allocation.status == MemberAllocation.Status.PROPOSED
    assert allocation.currency == settings.DEFAULT_CURRENCY
    assert AuditEvent.objects.filter(action="finance.allocation_proposed").exists()


def test_allocation_validation(admin_user, member_user, project):
    with pytest.raises(DomainError):
        create_allocation(
            actor=admin_user,
            data={
                "project": project,
                "user": member_user,
                "basis": MemberAllocation.Basis.FIXED,
                "basis_value": Decimal("900.00"),
                "allocated_amount": Decimal("1000.00"),
            },
        )
    with pytest.raises(DomainError):
        create_allocation(
            actor=admin_user,
            data={
                "project": project,
                "user": member_user,
                "basis": MemberAllocation.Basis.PERCENTAGE,
                "basis_value": Decimal("0.00"),
                "allocated_amount": Decimal("100.00"),
            },
        )
    with pytest.raises(DomainError):
        create_allocation(
            actor=admin_user,
            data={
                "project": project,
                "user": member_user,
                "basis": MemberAllocation.Basis.PERCENTAGE,
                "basis_value": Decimal("101.00"),
                "allocated_amount": Decimal("100.00"),
            },
        )
    percentage = create_allocation(
        actor=admin_user,
        data={
            "project": project,
            "user": member_user,
            "basis": MemberAllocation.Basis.PERCENTAGE,
            "basis_value": Decimal("25.50"),
            "allocated_amount": Decimal("255.00"),
        },
    )
    assert percentage.basis_value == Decimal("25.50")


def test_allocation_approval_enforces_pool_and_records_exception(
    admin_user, project, member_user, other_member_user
):
    with pytest.raises(DomainError):
        first = create_allocation(
            actor=admin_user,
            data={
                "project": project,
                "user": member_user,
                "basis": MemberAllocation.Basis.FIXED,
                "allocated_amount": Decimal("600.00"),
            },
        )
        approve_allocation(actor=admin_user, allocation_id=first.id)

    set_project_budget(
        actor=admin_user,
        project_id=project.id,
        data={"approved_amount": Decimal("1000.00")},
    )
    first = MemberAllocation.objects.get(user=member_user, project=project)
    approved = approve_allocation(actor=admin_user, allocation_id=first.id)
    assert approved.status == MemberAllocation.Status.APPROVED
    assert approved.approved_by_id == admin_user.id

    second = create_allocation(
        actor=admin_user,
        data={
            "project": project,
            "user": other_member_user,
            "basis": MemberAllocation.Basis.FIXED,
            "allocated_amount": Decimal("500.00"),
        },
    )
    with pytest.raises(DomainError):
        approve_allocation(actor=admin_user, allocation_id=second.id)
    with pytest.raises(DomainError):
        approve_allocation(
            actor=admin_user,
            allocation_id=second.id,
            allow_over_allocation=True,
            exception_reason="   ",
        )
    exception_approved = approve_allocation(
        actor=admin_user,
        allocation_id=second.id,
        allow_over_allocation=True,
        exception_reason="Lead agreed to extra scope",
    )
    assert exception_approved.status == MemberAllocation.Status.APPROVED
    assert exception_approved.exception_approved is True
    assert exception_approved.exception_reason == "Lead agreed to extra scope"
    assert exception_approved.exception_approved_by_id == admin_user.id
    assert exception_approved.exception_approved_at is not None
    assert AuditEvent.objects.filter(
        action="finance.allocation_approved_with_exception",
        target_id=str(second.id),
    ).exists()


def test_percentage_allocations_cannot_exceed_100(
    admin_user, project, member_user, other_member_user
):
    set_project_budget(
        actor=admin_user,
        project_id=project.id,
        data={"approved_amount": Decimal("20000.00")},
    )
    first = create_allocation(
        actor=admin_user,
        data={
            "project": project,
            "user": member_user,
            "basis": MemberAllocation.Basis.PERCENTAGE,
            "basis_value": Decimal("60.00"),
            "allocated_amount": Decimal("6000.00"),
        },
    )
    approve_allocation(actor=admin_user, allocation_id=first.id)
    second = create_allocation(
        actor=admin_user,
        data={
            "project": project,
            "user": other_member_user,
            "basis": MemberAllocation.Basis.PERCENTAGE,
            "basis_value": Decimal("50.00"),
            "allocated_amount": Decimal("5000.00"),
        },
    )
    with pytest.raises(DomainError):
        approve_allocation(actor=admin_user, allocation_id=second.id)


def test_allocation_lifecycle_permissions_and_edits(
    admin_user, member_user, other_member_user, project
):
    set_project_budget(
        actor=admin_user,
        project_id=project.id,
        data={"approved_amount": Decimal("1000.00")},
    )
    with pytest.raises(PermissionDeniedError):
        create_allocation(
            actor=member_user,
            data={
                "project": project,
                "user": member_user,
                "basis": MemberAllocation.Basis.FIXED,
                "allocated_amount": Decimal("100.00"),
            },
        )
    allocation = create_allocation(
        actor=admin_user,
        data={
            "project": project,
            "user": member_user,
            "basis": MemberAllocation.Basis.FIXED,
            "allocated_amount": Decimal("400.00"),
        },
    )
    edited = update_allocation(
        actor=admin_user,
        allocation_id=allocation.id,
        data={"allocated_amount": Decimal("450.00"), "description": "Updated"},
    )
    assert edited.allocated_amount == Decimal("450.00")
    assert edited.basis_value == Decimal("450.00")
    with pytest.raises(DomainError):
        mark_allocation_paid(actor=admin_user, allocation_id=allocation.id)
    approve_allocation(actor=admin_user, allocation_id=allocation.id)
    with pytest.raises(DomainError):
        update_allocation(
            actor=admin_user,
            allocation_id=allocation.id,
            data={"allocated_amount": Decimal("10.00")},
        )
    paid = mark_allocation_paid(actor=admin_user, allocation_id=allocation.id)
    assert paid.status == MemberAllocation.Status.PAID
    with pytest.raises(DomainError):
        cancel_allocation(actor=admin_user, allocation_id=allocation.id)

    proposed = create_allocation(
        actor=admin_user,
        data={
            "project": project,
            "user": other_member_user,
            "basis": MemberAllocation.Basis.FIXED,
            "allocated_amount": Decimal("50.00"),
        },
    )
    cancelled = cancel_allocation(actor=admin_user, allocation_id=proposed.id, reason="Changed")
    assert cancelled.status == MemberAllocation.Status.CANCELLED
    assert AuditEvent.objects.filter(action="finance.allocation_cancelled").exists()


# --- Summary totals -----------------------------------------------------------------


def test_project_finance_totals_are_consistent(
    admin_user, project, category, member_user, other_member_user
):
    set_project_budget(
        actor=admin_user,
        project_id=project.id,
        data={"approved_amount": Decimal("1000.00")},
    )
    approved_expense = create_expense(
        actor=admin_user,
        data={
            "project": project,
            "category": category,
            "description": "Hosting",
            "amount": Decimal("200.00"),
        },
    )
    approve_expense(actor=admin_user, expense_id=approved_expense.id)
    create_expense(
        actor=admin_user,
        data={
            "project": project,
            "category": category,
            "description": "Draft expense",
            "amount": Decimal("50.00"),
        },
    )
    voided_expense = create_expense(
        actor=admin_user,
        data={
            "project": project,
            "category": category,
            "description": "Voided expense",
            "amount": Decimal("30.00"),
        },
    )
    void_expense(actor=admin_user, expense_id=voided_expense.id)

    received = create_payment(
        actor=admin_user,
        data={"project": project, "amount": Decimal("400.00")},
    )
    change_payment_status(
        actor=admin_user,
        payment_id=received.id,
        new_status=Payment.Status.RECEIVED,
    )
    create_payment(actor=admin_user, data={"project": project, "amount": Decimal("100.00")})

    approved_alloc = create_allocation(
        actor=admin_user,
        data={
            "project": project,
            "user": member_user,
            "basis": MemberAllocation.Basis.FIXED,
            "allocated_amount": Decimal("300.00"),
        },
    )
    approve_allocation(actor=admin_user, allocation_id=approved_alloc.id)
    paid_alloc = create_allocation(
        actor=admin_user,
        data={
            "project": project,
            "user": other_member_user,
            "basis": MemberAllocation.Basis.FIXED,
            "allocated_amount": Decimal("100.00"),
        },
    )
    approve_allocation(actor=admin_user, allocation_id=paid_alloc.id)
    mark_allocation_paid(actor=admin_user, allocation_id=paid_alloc.id)
    create_allocation(
        actor=admin_user,
        data={
            "project": project,
            "user": member_user,
            "basis": MemberAllocation.Basis.FIXED,
            "allocated_amount": Decimal("50.00"),
        },
    )

    totals = get_project_finance_totals(project)
    assert totals["currency"] == settings.DEFAULT_CURRENCY
    assert totals["distributable_pool"] == "1000.00"
    assert totals["approved_expenses_total"] == "200.00"
    assert totals["expenses_by_status"]["draft"] == "50.00"
    assert totals["expenses_by_status"]["voided"] == "30.00"
    assert totals["received_payments_total"] == "400.00"
    assert totals["payments_by_status"]["pending"] == "100.00"
    assert totals["outstanding_balance"] == "600.00"
    assert totals["committed_allocations_total"] == "400.00"
    assert totals["remaining_pool"] == "600.00"
    assert totals["allocations_by_status"]["proposed"] == "50.00"
    assert totals["approved_percentage"] == "0.00"


def test_outstanding_balance_never_negative(admin_user, project):
    set_project_budget(
        actor=admin_user,
        project_id=project.id,
        data={"approved_amount": Decimal("100.00")},
    )
    payment = create_payment(
        actor=admin_user,
        data={"project": project, "amount": Decimal("150.00")},
    )
    change_payment_status(
        actor=admin_user,
        payment_id=payment.id,
        new_status=Payment.Status.RECEIVED,
    )
    totals = get_project_finance_totals(project)
    assert totals["received_payments_total"] == "150.00"
    assert totals["outstanding_balance"] == "0.00"
