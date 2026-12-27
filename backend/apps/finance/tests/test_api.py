from decimal import Decimal

import pytest

from apps.finance.models import Expense, MemberAllocation, Payment

pytestmark = pytest.mark.django_db


def _finance_urls(project_id, expense_id=None, payment_id=None, allocation_id=None) -> list[str]:
    urls = [
        f"/api/v1/finance/projects/{project_id}/summary/",
        f"/api/v1/finance/projects/{project_id}/budget/",
        "/api/v1/finance/expense-categories/",
        "/api/v1/finance/expenses/",
        "/api/v1/finance/payments/",
        "/api/v1/finance/allocations/",
    ]
    if expense_id:
        urls.extend(
            [
                f"/api/v1/finance/expenses/{expense_id}/",
                f"/api/v1/finance/expenses/{expense_id}/approve/",
            ]
        )
    if payment_id:
        urls.extend(
            [
                f"/api/v1/finance/payments/{payment_id}/",
                f"/api/v1/finance/payments/{payment_id}/status/",
            ]
        )
    if allocation_id:
        urls.extend(
            [
                f"/api/v1/finance/allocations/{allocation_id}/",
                f"/api/v1/finance/allocations/{allocation_id}/approve/",
            ]
        )
    return urls


def test_finance_endpoints_reject_members_and_anonymous(api_client, member_user, project, category):
    api_client.force_authenticate(user=member_user)
    for url in _finance_urls(project.id):
        response = api_client.get(url)
        assert response.status_code == 403, url

    denied_expense = api_client.post(
        "/api/v1/finance/expenses/",
        {
            "project": str(project.id),
            "category": str(category.id),
            "description": "Nope",
            "amount": "10.00",
        },
        format="json",
    )
    assert denied_expense.status_code == 403

    budget_denied = api_client.put(
        f"/api/v1/finance/projects/{project.id}/budget/",
        {"approved_amount": "100.00"},
        format="json",
    )
    assert budget_denied.status_code == 403

    api_client.force_authenticate(user=None)
    assert api_client.get(f"/api/v1/finance/projects/{project.id}/summary/").status_code in (
        401,
        403,
    )


def test_finance_api_full_flow(api_client, admin_user, member_user, project, category):
    api_client.force_authenticate(user=admin_user)

    budget_response = api_client.put(
        f"/api/v1/finance/projects/{project.id}/budget/",
        {"approved_amount": "2000.00", "notes": "Initial budget"},
        format="json",
    )
    assert budget_response.status_code == 200
    budget_data = budget_response.json()
    assert budget_data["approved_amount"] == "2000.00"
    assert len(budget_data["revisions"]) == 1

    revised = api_client.put(
        f"/api/v1/finance/projects/{project.id}/budget/",
        {"approved_amount": "2500.00", "notes": "Revision"},
        format="json",
    )
    assert revised.status_code == 200
    assert len(revised.json()["revisions"]) == 2

    category_response = api_client.post(
        "/api/v1/finance/expense-categories/",
        {"name": "Design tools", "code": "design_tools", "is_recurring": True},
        format="json",
    )
    assert category_response.status_code == 201
    categories = api_client.get("/api/v1/finance/expense-categories/")
    assert categories.status_code == 200
    assert any(item["code"] == "design_tools" for item in categories.json())

    expense_response = api_client.post(
        "/api/v1/finance/expenses/",
        {
            "project": str(project.id),
            "category": str(category.id),
            "description": "Hosting fee",
            "amount": "300.00",
            "incurred_on": "2026-12-01",
            "vendor": "Cloud Host",
        },
        format="json",
    )
    assert expense_response.status_code == 201, expense_response.content
    expense_data = expense_response.json()
    assert expense_data["status"] == "draft"
    assert expense_data["amount"] == "300.00"
    approved_expense = api_client.post(
        f"/api/v1/finance/expenses/{expense_data['id']}/approve/",
        {},
        format="json",
    )
    assert approved_expense.status_code == 200
    assert approved_expense.json()["status"] == "approved"

    expense_list = api_client.get(f"/api/v1/finance/expenses/?project={project.id}&status=approved")
    assert expense_list.status_code == 200
    assert expense_list.json()["count"] == 1

    payment_response = api_client.post(
        "/api/v1/finance/payments/",
        {
            "project": str(project.id),
            "amount": "1000.00",
            "method": "Bank transfer",
            "reference": "TXN-001",
        },
        format="json",
    )
    assert payment_response.status_code == 201, payment_response.content
    payment_data = payment_response.json()
    assert payment_data["status"] == "pending"
    payment_data_id = payment_data["id"]
    received = api_client.post(
        f"/api/v1/finance/payments/{payment_data_id}/status/",
        {"status": "received"},
        format="json",
    )
    assert received.status_code == 200
    assert received.json()["status"] == "received"
    assert received.json()["received_on"] is not None

    allocation_response = api_client.post(
        "/api/v1/finance/allocations/",
        {
            "project": str(project.id),
            "user": str(member_user.id),
            "basis": "fixed",
            "allocated_amount": "800.00",
            "description": "Build share",
        },
        format="json",
    )
    assert allocation_response.status_code == 201, allocation_response.content
    allocation_data = allocation_response.json()
    assert allocation_data["basis_value"] == "800.00"
    approval = api_client.post(
        f"/api/v1/finance/allocations/{allocation_data['id']}/approve/",
        {},
        format="json",
    )
    assert approval.status_code == 200
    assert approval.json()["status"] == "approved"
    paid = api_client.post(
        f"/api/v1/finance/allocations/{allocation_data['id']}/mark-paid/",
        {},
        format="json",
    )
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"

    allocation_list = api_client.get(f"/api/v1/finance/allocations/?project={project.id}")
    assert allocation_list.status_code == 200
    assert allocation_list.json()["count"] == 1

    summary = api_client.get(f"/api/v1/finance/projects/{project.id}/summary/")
    assert summary.status_code == 200
    summary_data = summary.json()
    assert summary_data["distributable_pool"] == "2500.00"
    assert summary_data["expenses"]["approved_total"] == "300.00"
    assert summary_data["payments"]["received_total"] == "1000.00"
    assert summary_data["outstanding_balance"] == "1500.00"
    assert summary_data["allocations"]["committed_total"] == "800.00"
    assert summary_data["allocations"]["remaining_pool"] == "1700.00"


def test_co_admin_can_manage_finance(api_client, co_admin_user, project):
    api_client.force_authenticate(user=co_admin_user)
    response = api_client.put(
        f"/api/v1/finance/projects/{project.id}/budget/",
        {"approved_amount": "500.00"},
        format="json",
    )
    assert response.status_code == 200
    assert api_client.get(f"/api/v1/finance/projects/{project.id}/summary/").status_code == 200


def test_finance_api_validation_and_over_allocation_exception(
    api_client, admin_user, member_user, project, category
):
    api_client.force_authenticate(user=admin_user)
    invalid_expense = api_client.post(
        "/api/v1/finance/expenses/",
        {
            "project": str(project.id),
            "category": str(category.id),
            "description": "Bad amount",
            "amount": "0.00",
        },
        format="json",
    )
    assert invalid_expense.status_code == 400

    duplicate_category = api_client.post(
        "/api/v1/finance/expense-categories/",
        {"name": "Another hosting", "code": "hosting"},
        format="json",
    )
    assert duplicate_category.status_code == 409

    api_client.put(
        f"/api/v1/finance/projects/{project.id}/budget/",
        {"approved_amount": "100.00"},
        format="json",
    )
    allocation = api_client.post(
        "/api/v1/finance/allocations/",
        {
            "project": str(project.id),
            "user": str(member_user.id),
            "basis": "fixed",
            "allocated_amount": "150.00",
        },
        format="json",
    )
    assert allocation.status_code == 201
    allocation_id = allocation.json()["id"]
    denied = api_client.post(
        f"/api/v1/finance/allocations/{allocation_id}/approve/",
        {},
        format="json",
    )
    assert denied.status_code == 400
    assert "distributable pool" in denied.json()["detail"]
    missing_reason = api_client.post(
        f"/api/v1/finance/allocations/{allocation_id}/approve/",
        {"allow_over_allocation": True, "exception_reason": ""},
        format="json",
    )
    assert missing_reason.status_code == 400
    approved = api_client.post(
        f"/api/v1/finance/allocations/{allocation_id}/approve/",
        {"allow_over_allocation": True, "exception_reason": "Approved by owner"},
        format="json",
    )
    assert approved.status_code == 200
    assert approved.json()["exception_approved"] is True
    assert approved.json()["exception_reason"] == "Approved by owner"


def test_finance_list_permissions_for_created_records(
    api_client, admin_user, member_user, project, category
):
    from apps.finance.services.allocation_service import create_allocation
    from apps.finance.services.expense_service import create_expense
    from apps.finance.services.payment_service import create_payment

    expense = create_expense(
        actor=admin_user,
        data={
            "project": project,
            "category": category,
            "description": "Server",
            "amount": Decimal("10.00"),
        },
    )
    payment = create_payment(
        actor=admin_user,
        data={"project": project, "amount": Decimal("20.00")},
    )
    allocation = create_allocation(
        actor=admin_user,
        data={
            "project": project,
            "user": member_user,
            "basis": MemberAllocation.Basis.FIXED,
            "allocated_amount": Decimal("5.00"),
        },
    )
    assert Expense.objects.filter(pk=expense.id).exists()
    assert Payment.objects.filter(pk=payment.id).exists()

    api_client.force_authenticate(user=member_user)
    for url in _finance_urls(
        project.id,
        expense_id=expense.id,
        payment_id=payment.id,
        allocation_id=allocation.id,
    ):
        assert api_client.get(url).status_code == 403, url
