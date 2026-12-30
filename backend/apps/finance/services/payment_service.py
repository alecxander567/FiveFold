"""Client payment recording and status services."""

from typing import Any

from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.services import record_audit_event
from apps.finance.models import Payment
from apps.finance.services.finance_policy import (
    assert_finance_admin,
    get_project_for_finance,
    money,
    parse_money,
    resolve_project_currency,
)
from common.exceptions import DomainError, NotFoundError

PAYMENT_EDITABLE_STATUSES = (Payment.Status.PENDING,)
PAYMENT_STATUS_TRANSITIONS: dict[str, set[str]] = {
    Payment.Status.PENDING: {
        Payment.Status.RECEIVED,
        Payment.Status.FAILED,
        Payment.Status.VOIDED,
    },
    Payment.Status.RECEIVED: {Payment.Status.REFUNDED, Payment.Status.VOIDED},
    Payment.Status.FAILED: {Payment.Status.VOIDED},
    Payment.Status.REFUNDED: set(),
    Payment.Status.VOIDED: set(),
}


def get_payment(payment_id: object) -> Payment:
    payment = (
        Payment.objects.select_related("project", "client", "recorded_by")
        .filter(pk=payment_id)
        .first()
    )
    if payment is None:
        raise NotFoundError("Payment not found.")
    return payment


def _snapshot(payment: Payment) -> dict[str, Any]:
    return {
        "project_id": str(payment.project_id),
        "client_id": str(payment.client_id),
        "amount": money(payment.amount),
        "currency": payment.currency,
        "status": payment.status,
        "received_on": payment.received_on.isoformat() if payment.received_on else None,
    }


def create_payment(
    *,
    actor: User,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> Payment:
    assert_finance_admin(actor, "manage client payments")
    project_data = data.get("project")
    if project_data is None:
        raise DomainError("A project is required for a payment.")
    project = get_project_for_finance(project_data.id)
    client = data.get("client") or project.client
    if client.id != project.client_id:
        raise DomainError("The payment client must match the project client.")
    amount = parse_money(data.get("amount"), "Payment amount")
    currency = resolve_project_currency(project, data.get("currency"))
    received_on = data.get("received_on")
    method = (data.get("method") or "").strip()[:60]
    reference = (data.get("reference") or "").strip()[:120]

    with transaction.atomic():
        payment = Payment.objects.create(
            project=project,
            client=client,
            amount=amount,
            currency=currency,
            received_on=received_on,
            method=method,
            reference=reference,
            status=Payment.Status.PENDING,
            recorded_by=actor,
        )
        record_audit_event(
            action="finance.payment_created",
            target_type="finance_payment",
            target_id=payment.id,
            actor=actor,
            after=_snapshot(payment),
            request=request,
        )
    return get_payment(payment.id)


def update_payment(
    *,
    actor: User,
    payment_id: object,
    data: dict[str, Any],
    request: HttpRequest | None = None,
) -> Payment:
    assert_finance_admin(actor, "manage client payments")
    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update(of=("self",))
            .select_related("project", "client")
            .filter(pk=payment_id)
            .first()
        )
        if payment is None:
            raise NotFoundError("Payment not found.")
        if payment.status not in PAYMENT_EDITABLE_STATUSES:
            raise DomainError("Only pending payments can be edited. Change the status instead.")
        changed: dict[str, Any] = {}
        if "amount" in data:
            amount = parse_money(data["amount"], "Payment amount")
            if amount != payment.amount:
                changed["amount"] = amount
        if "currency" in data:
            currency = resolve_project_currency(payment.project, data.get("currency"))
            if currency != payment.currency:
                changed["currency"] = currency
        if "received_on" in data and data["received_on"] != payment.received_on:
            changed["received_on"] = data["received_on"]
        if "method" in data:
            method = (data.get("method") or "").strip()[:60]
            if method != payment.method:
                changed["method"] = method
        if "reference" in data:
            reference = (data.get("reference") or "").strip()[:120]
            if reference != payment.reference:
                changed["reference"] = reference
        if not changed:
            return get_payment(payment.id)

        before = _snapshot(payment)
        for field, value in changed.items():
            setattr(payment, field, value)
        payment.save(update_fields=[*changed.keys(), "updated_at"])
        record_audit_event(
            action="finance.payment_updated",
            target_type="finance_payment",
            target_id=payment.id,
            actor=actor,
            before=before,
            after={"changed_fields": sorted(changed.keys()), **_snapshot(payment)},
            request=request,
        )
    return get_payment(payment.id)


def change_payment_status(
    *,
    actor: User,
    payment_id: object,
    new_status: str,
    request: HttpRequest | None = None,
) -> Payment:
    assert_finance_admin(actor, "update client payments")
    if new_status not in Payment.Status.values:
        raise DomainError("Invalid payment status.")
    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update(of=("self",))
            .select_related("project", "client")
            .filter(pk=payment_id)
            .first()
        )
        if payment is None:
            raise NotFoundError("Payment not found.")
        if new_status == payment.status:
            return get_payment(payment.id)
        allowed = PAYMENT_STATUS_TRANSITIONS.get(payment.status, set())
        if new_status not in allowed:
            raise DomainError(
                f"Cannot change payment status from '{payment.status}' to '{new_status}'."
            )
        previous = payment.status
        payment.status = new_status
        update_fields = ["status", "updated_at"]
        if new_status == Payment.Status.RECEIVED and payment.received_on is None:
            payment.received_on = timezone.localdate()
            update_fields.append("received_on")
        payment.save(update_fields=update_fields)
        record_audit_event(
            action="finance.payment_status_changed",
            target_type="finance_payment",
            target_id=payment.id,
            actor=actor,
            before={"status": previous},
            after=_snapshot(payment),
            request=request,
        )
    return get_payment(payment.id)
