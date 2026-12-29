"""End-to-end workflow test across all major modules.

Covers: member approval -> client request link -> public submission -> team
notification -> accept and convert to project -> task assignment and completion
review -> finance budget/expense/payment/allocation -> showcase publish ->
audit log read.
"""

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import MemberProfile, User
from apps.accounts.services.member_service import approve_member
from apps.accounts.tests.conftest import create_test_user
from apps.audit.models import AuditEvent
from apps.client_requests.models import Submission
from apps.finance.models import ExpenseCategory
from apps.notifications.models import Notification
from apps.tasks.models import TaskCompletion

pytestmark = pytest.mark.django_db


def _submission_payload() -> dict:
    return {
        "submitted_name": "Jane Prospect",
        "submitted_email": "jane@prospect.test",
        "submitted_phone": "0917-111-2222",
        "answers": {
            "project_type": "website",
            "project_details": "We need a company website with a contact form.",
            "estimated_budget": "25k_50k",
            "timeline_start": "2026-01-10",
            "timeline_end": "2026-02-20",
            "features": ["responsive", "user_accounts"],
        },
    }


def test_full_platform_workflow():
    admin = create_test_user("e2e-admin@example.com", role=User.Role.ADMIN)
    member = create_test_user("e2e-member@example.com")
    pending = create_test_user(
        "e2e-pending@example.com",
        approval_status=MemberProfile.ApprovalStatus.PENDING,
    )
    api = APIClient()

    # 1. Approve a pending member.
    approve_member(actor=admin, user_id=pending.id)
    assert AuditEvent.objects.filter(action="member.approved").exists()

    # 2. Admin creates a secure client request link.
    api.force_authenticate(user=admin)
    link_response = api.post(
        "/api/v1/client-request-links/",
        {"expires_in_days": 7},
        format="json",
    )
    assert link_response.status_code == 201, link_response.content
    token = link_response.json()["token"]

    # 3. Client submits the public form without an account.
    api.force_authenticate(user=None)
    submit_response = api.post(
        f"/api/v1/public/request-forms/{token}/submit/",
        _submission_payload(),
        format="json",
    )
    assert submit_response.status_code == 201, submit_response.content
    submission = Submission.objects.get()
    assert Notification.objects.filter(event_type="client_request.submitted").exists()

    # 4. Admin accepts and converts the submission into a project.
    api.force_authenticate(user=admin)
    accept_response = api.post(
        f"/api/v1/client-requests/submissions/{submission.id}/accept/",
        {},
        format="json",
    )
    assert accept_response.status_code == 200, accept_response.content
    convert_response = api.post(
        f"/api/v1/client-requests/submissions/{submission.id}/convert/",
        {"name": "Jane Prospect Website"},
        format="json",
    )
    assert convert_response.status_code == 201, convert_response.content
    project_id = convert_response.json()["id"]

    from apps.projects.services.project_service import add_project_member

    add_project_member(actor=admin, project_id=project_id, user=member)

    # 5. Create and assign a task; member submits proof; admin approves.
    task_response = api.post(
        "/api/v1/tasks/",
        {
            "project": project_id,
            "title": "Build the landing page",
            "assignee": str(member.id),
        },
        format="json",
    )
    assert task_response.status_code == 201, task_response.content
    task_id = task_response.json()["id"]

    api.force_authenticate(user=member)
    completion_response = api.post(
        f"/api/v1/tasks/{task_id}/completions/",
        {"documentation": "Landing page built and deployed to staging."},
        format="json",
    )
    assert completion_response.status_code == 201, completion_response.content
    completion_id = TaskCompletion.objects.get(task_id=task_id).id

    api.force_authenticate(user=admin)
    approve_response = api.post(
        f"/api/v1/tasks/{task_id}/completions/{completion_id}/approve/",
        {},
        format="json",
    )
    assert approve_response.status_code == 200, approve_response.content
    assert approve_response.json()["status"] == "done"

    # 6. Finance: budget, expense, payment, and member allocation.
    budget = api.put(
        f"/api/v1/finance/projects/{project_id}/budget/",
        {"approved_amount": "1000.00", "notes": "Agreed budget"},
        format="json",
    )
    assert budget.status_code == 200, budget.content

    category = ExpenseCategory.objects.get(code="hosting")
    expense = api.post(
        "/api/v1/finance/expenses/",
        {
            "project": project_id,
            "category": str(category.id),
            "description": "Hosting fee",
            "amount": "100.00",
            "incurred_on": "2026-12-01",
        },
        format="json",
    )
    assert expense.status_code == 201, expense.content
    approve_expense = api.post(
        f"/api/v1/finance/expenses/{expense.json()['id']}/approve/",
        {},
        format="json",
    )
    assert approve_expense.status_code == 200, approve_expense.content

    payment = api.post(
        "/api/v1/finance/payments/",
        {
            "project": project_id,
            "amount": "600.00",
            "method": "Bank transfer",
            "reference": "E2E-001",
        },
        format="json",
    )
    assert payment.status_code == 201, payment.content
    received = api.post(
        f"/api/v1/finance/payments/{payment.json()['id']}/status/",
        {"status": "received"},
        format="json",
    )
    assert received.status_code == 200, received.content

    allocation = api.post(
        "/api/v1/finance/allocations/",
        {
            "project": project_id,
            "user": str(member.id),
            "basis": "fixed",
            "allocated_amount": "300.00",
            "description": "Build share",
        },
        format="json",
    )
    assert allocation.status_code == 201, allocation.content
    approved_allocation = api.post(
        f"/api/v1/finance/allocations/{allocation.json()['id']}/approve/",
        {},
        format="json",
    )
    assert approved_allocation.status_code == 200, approved_allocation.content

    summary = api.get(f"/api/v1/finance/projects/{project_id}/summary/")
    assert summary.status_code == 200
    assert summary.json()["outstanding_balance"] == "400.00"

    # 7. Project moves through statuses to completed.
    for next_status in ("planning", "in_progress", "review", "completed"):
        status_response = api.post(
            f"/api/v1/projects/{project_id}/status/",
            {"status": next_status},
            format="json",
        )
        assert status_response.status_code == 200, status_response.content

    # 8. Showcases: project and member, reviewed and published.
    project_showcase = api.post(
        "/api/v1/portfolio/project-showcases/",
        {
            "project": project_id,
            "public_title": "Jane Prospect Website",
            "public_summary": "A fast company website.",
            "technology_tags": ["Django", "React"],
        },
        format="json",
    )
    assert project_showcase.status_code == 201, project_showcase.content
    showcase_id = project_showcase.json()["id"]
    for action in ("submit", "approve", "publish"):
        response = api.post(
            f"/api/v1/portfolio/project-showcases/{showcase_id}/{action}/",
            {},
            format="json",
        )
        assert response.status_code == 200, (action, response.content)

    member_showcase = api.post(
        "/api/v1/portfolio/member-showcases/",
        {"public_name": "E2E Member", "public_title": "Developer"},
        format="json",
    )
    assert member_showcase.status_code == 201, member_showcase.content
    member_showcase_id = member_showcase.json()["id"]
    for action in ("submit", "approve", "publish"):
        response = api.post(
            f"/api/v1/portfolio/member-showcases/{member_showcase_id}/{action}/",
            {},
            format="json",
        )
        assert response.status_code == 200, (action, response.content)

    api.force_authenticate(user=None)
    assert api.get("/api/v1/public/portfolio/projects/").json()["count"] == 1
    assert api.get("/api/v1/public/portfolio/members/").json()["count"] == 1

    # 9. Admin can read the audit trail; members cannot.
    api.force_authenticate(user=member)
    assert api.get("/api/v1/audit/events/").status_code == 403

    api.force_authenticate(user=admin)
    audit_response = api.get("/api/v1/audit/events/?action=client_request.converted")
    assert audit_response.status_code == 200
    assert audit_response.json()["count"] == 1
    assert AuditEvent.objects.filter(action="portfolio.project_showcase_published").exists()
    assert AuditEvent.objects.filter(target_type="finance_expense").exists()
