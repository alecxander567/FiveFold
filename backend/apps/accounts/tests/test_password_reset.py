from datetime import timedelta

import pytest
from django.contrib.auth.hashers import check_password
from django.core import mail
from django.utils import timezone

from apps.accounts.models import PasswordResetCode
from apps.accounts.services import password_reset_service
from apps.accounts.tests.conftest import PASSWORD
from apps.audit.models import AuditEvent
from apps.notifications.models import EmailDelivery
from apps.notifications.services.email_service import deliver_email
from common.exceptions import DomainError

pytestmark = pytest.mark.django_db

NEW_PASSWORD = "N3w-Str0ng-Pass-456!"


def _latest_code(email: str = "member@example.com") -> str:
    delivery = (
        EmailDelivery.objects.filter(
            template_key="password_reset_code",
            recipient_email=email,
        )
        .order_by("-created_at")
        .first()
    )
    assert delivery is not None
    return delivery.context_json["code"]


def test_request_password_reset_sends_hashed_code_email(member_user):
    result = password_reset_service.request_password_reset(email="Member@Example.com")

    assert result is True
    reset_code = PasswordResetCode.objects.get(user=member_user)
    code = _latest_code(member_user.email)
    assert len(code) == 6
    assert code.isdigit()
    assert reset_code.code_hash != code
    assert check_password(code, reset_code.code_hash)
    assert reset_code.expires_at > timezone.now()
    assert reset_code.used_at is None

    audit = AuditEvent.objects.get(action="password_reset.requested")
    assert code not in str(audit.after_json)

    delivery = EmailDelivery.objects.get(template_key="password_reset_code")
    assert delivery.recipient_email == member_user.email
    mail.outbox = []
    sent = deliver_email(delivery.id)
    assert sent.status == EmailDelivery.Status.SENT
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [member_user.email]
    assert code in mail.outbox[0].body
    assert "10 minutes" in mail.outbox[0].body


def test_request_password_reset_ignores_unknown_and_inactive_emails(rejected_user):
    assert password_reset_service.request_password_reset(email="missing@example.com") is False
    assert password_reset_service.request_password_reset(email=rejected_user.email) is False

    assert PasswordResetCode.objects.count() == 0
    assert EmailDelivery.objects.count() == 0


def test_new_reset_request_invalidates_previous_code(member_user):
    password_reset_service.request_password_reset(email=member_user.email)
    first_code = _latest_code(member_user.email)
    password_reset_service.request_password_reset(email=member_user.email)
    second_code = _latest_code(member_user.email)

    assert PasswordResetCode.objects.filter(used_at__isnull=True).count() == 1

    with pytest.raises(DomainError, match="Invalid or expired"):
        password_reset_service.reset_password_with_code(
            email=member_user.email,
            code=first_code,
            new_password=NEW_PASSWORD,
        )

    password_reset_service.reset_password_with_code(
        email=member_user.email,
        code=second_code,
        new_password=NEW_PASSWORD,
    )
    member_user.refresh_from_db()
    assert member_user.check_password(NEW_PASSWORD)


def test_reset_password_with_valid_code_changes_password_once(member_user):
    password_reset_service.request_password_reset(email=member_user.email)
    code = _latest_code(member_user.email)

    user = password_reset_service.reset_password_with_code(
        email=member_user.email,
        code=code,
        new_password=NEW_PASSWORD,
    )

    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)
    assert not user.check_password(PASSWORD)
    reset_code = PasswordResetCode.objects.get(user=member_user)
    assert reset_code.used_at is not None
    assert AuditEvent.objects.filter(action="password_reset.completed").exists()

    with pytest.raises(DomainError, match="Invalid or expired"):
        password_reset_service.reset_password_with_code(
            email=member_user.email,
            code=code,
            new_password=NEW_PASSWORD,
        )


def test_reset_password_rejects_wrong_code_and_limits_attempts(member_user):
    password_reset_service.request_password_reset(email=member_user.email)
    code = _latest_code(member_user.email)
    wrong_code = "000000" if code != "000000" else "111111"

    for _ in range(4):
        with pytest.raises(DomainError, match="Invalid or expired"):
            password_reset_service.reset_password_with_code(
                email=member_user.email,
                code=wrong_code,
                new_password=NEW_PASSWORD,
            )
    assert PasswordResetCode.objects.get().attempts == 4

    with pytest.raises(DomainError, match="Too many failed attempts"):
        password_reset_service.reset_password_with_code(
            email=member_user.email,
            code=wrong_code,
            new_password=NEW_PASSWORD,
        )
    assert PasswordResetCode.objects.get().attempts == 5

    with pytest.raises(DomainError, match="Too many failed attempts"):
        password_reset_service.reset_password_with_code(
            email=member_user.email,
            code=code,
            new_password=NEW_PASSWORD,
        )


def test_reset_password_rejects_expired_code(member_user):
    password_reset_service.request_password_reset(email=member_user.email)
    code = _latest_code(member_user.email)
    PasswordResetCode.objects.filter(user=member_user).update(
        expires_at=timezone.now() - timedelta(minutes=1)
    )

    with pytest.raises(DomainError, match="Invalid or expired"):
        password_reset_service.reset_password_with_code(
            email=member_user.email,
            code=code,
            new_password=NEW_PASSWORD,
        )


def test_reset_password_rejects_weak_password_without_using_code(member_user):
    password_reset_service.request_password_reset(email=member_user.email)
    code = _latest_code(member_user.email)

    with pytest.raises(DomainError):
        password_reset_service.reset_password_with_code(
            email=member_user.email,
            code=code,
            new_password="123",
        )
    assert PasswordResetCode.objects.get().used_at is None

    password_reset_service.reset_password_with_code(
        email=member_user.email,
        code=code,
        new_password=NEW_PASSWORD,
    )
    member_user.refresh_from_db()
    assert member_user.check_password(NEW_PASSWORD)


def test_reset_password_rejects_unknown_or_inactive_account(rejected_user):
    with pytest.raises(DomainError, match="Invalid or expired"):
        password_reset_service.reset_password_with_code(
            email="missing@example.com",
            code="123456",
            new_password=NEW_PASSWORD,
        )
    with pytest.raises(DomainError, match="Invalid or expired"):
        password_reset_service.reset_password_with_code(
            email=rejected_user.email,
            code="123456",
            new_password=NEW_PASSWORD,
        )


# --- Password reset API --------------------------------------------------------------


def test_password_reset_request_api_does_not_reveal_accounts(api_client, member_user):
    known = api_client.post(
        "/api/v1/auth/password-reset/",
        {"email": member_user.email},
        format="json",
    )
    unknown = api_client.post(
        "/api/v1/auth/password-reset/",
        {"email": "missing@example.com"},
        format="json",
    )

    assert known.status_code == 200
    assert unknown.status_code == 200
    assert known.json() == unknown.json()
    assert EmailDelivery.objects.filter(template_key="password_reset_code").count() == 1


def test_password_reset_confirm_api_changes_password(api_client, member_user):
    api_client.post(
        "/api/v1/auth/password-reset/",
        {"email": member_user.email},
        format="json",
    )
    code = _latest_code(member_user.email)

    mismatch = api_client.post(
        "/api/v1/auth/password-reset/confirm/",
        {
            "email": member_user.email,
            "code": code,
            "password": NEW_PASSWORD,
            "confirm_password": "Different-Pass-789!",
        },
        format="json",
    )
    assert mismatch.status_code == 400

    bad_code_format = api_client.post(
        "/api/v1/auth/password-reset/confirm/",
        {
            "email": member_user.email,
            "code": "123",
            "password": NEW_PASSWORD,
            "confirm_password": NEW_PASSWORD,
        },
        format="json",
    )
    assert bad_code_format.status_code == 400

    wrong_code = api_client.post(
        "/api/v1/auth/password-reset/confirm/",
        {
            "email": member_user.email,
            "code": "000000" if code != "000000" else "111111",
            "password": NEW_PASSWORD,
            "confirm_password": NEW_PASSWORD,
        },
        format="json",
    )
    assert wrong_code.status_code == 400

    changed = api_client.post(
        "/api/v1/auth/password-reset/confirm/",
        {
            "email": member_user.email,
            "code": code,
            "password": NEW_PASSWORD,
            "confirm_password": NEW_PASSWORD,
        },
        format="json",
    )
    assert changed.status_code == 200

    old_login = api_client.post(
        "/api/v1/auth/login/",
        {"email": member_user.email, "password": PASSWORD},
        format="json",
    )
    assert old_login.status_code == 400

    new_login = api_client.post(
        "/api/v1/auth/login/",
        {"email": member_user.email, "password": NEW_PASSWORD},
        format="json",
    )
    assert new_login.status_code == 200


def test_password_reset_endpoints_use_rate_limit_scopes():
    from rest_framework.throttling import ScopedRateThrottle

    from apps.accounts.api.views.auth import (
        PasswordResetConfirmView,
        PasswordResetRequestView,
    )

    assert PasswordResetRequestView.throttle_classes == [ScopedRateThrottle]
    assert PasswordResetRequestView.throttle_scope == "password_reset_request"
    assert PasswordResetConfirmView.throttle_classes == [ScopedRateThrottle]
    assert PasswordResetConfirmView.throttle_scope == "password_reset_confirm"
