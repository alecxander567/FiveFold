"""Password reset by one-time email code."""

import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from apps.accounts.models import PasswordResetCode, User
from apps.accounts.services.auth_service import normalize_email, validate_password_strength
from apps.audit.services import record_audit_event
from apps.notifications.services.notification_service import queue_event_email
from common.exceptions import DomainError

INVALID_CODE_MESSAGE = "Invalid or expired reset code."
TOO_MANY_ATTEMPTS_MESSAGE = "Too many failed attempts. Request a new reset code."


def generate_reset_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _ttl_minutes() -> int:
    return max(1, int(getattr(settings, "PASSWORD_RESET_CODE_TTL_MINUTES", 10)))


def _max_attempts() -> int:
    return max(1, int(getattr(settings, "PASSWORD_RESET_MAX_ATTEMPTS", 5)))


def request_password_reset(*, email: str, request: HttpRequest | None = None) -> bool:
    """Send a reset code to an active account email.

    Returns ``False`` when no active account matches. The API returns the same
    response either way so it does not reveal which emails have accounts.
    """
    user = User.objects.filter(email=normalize_email(email), is_active=True).first()
    if user is None:
        return False

    code = generate_reset_code()
    now = timezone.now()
    ttl_minutes = _ttl_minutes()
    with transaction.atomic():
        PasswordResetCode.objects.filter(user=user, used_at__isnull=True).update(used_at=now)
        reset_code = PasswordResetCode.objects.create(
            user=user,
            code_hash=make_password(code),
            expires_at=now + timedelta(minutes=ttl_minutes),
        )
        record_audit_event(
            action="password_reset.requested",
            target_type="user",
            target_id=user.id,
            actor=user,
            after={"email": user.email, "expires_at": reset_code.expires_at.isoformat()},
            request=request,
        )
        queue_event_email(
            event_key=f"password_reset:{reset_code.id}",
            recipient_email=user.email,
            template_key="password_reset_code",
            context={
                "full_name": user.get_full_name(),
                "code": code,
                "expires_minutes": ttl_minutes,
            },
        )
    return True


def reset_password_with_code(
    *,
    email: str,
    code: str,
    new_password: str,
    request: HttpRequest | None = None,
) -> User:
    """Set a new password when the latest code for the account is valid."""
    user = User.objects.filter(email=normalize_email(email), is_active=True).first()
    if user is None:
        raise DomainError(INVALID_CODE_MESSAGE)

    code = (code or "").strip()
    now = timezone.now()
    max_attempts = _max_attempts()
    error_message = ""

    with transaction.atomic():
        reset_code = (
            PasswordResetCode.objects.select_for_update(of=("self",))
            .filter(user=user, used_at__isnull=True)
            .order_by("-created_at")
            .first()
        )
        if reset_code is None or reset_code.expires_at <= now:
            raise DomainError(INVALID_CODE_MESSAGE)
        if reset_code.attempts >= max_attempts:
            raise DomainError(TOO_MANY_ATTEMPTS_MESSAGE)

        if not check_password(code, reset_code.code_hash):
            reset_code.attempts += 1
            reset_code.save(update_fields=["attempts"])
            if reset_code.attempts >= max_attempts:
                error_message = TOO_MANY_ATTEMPTS_MESSAGE
            else:
                error_message = INVALID_CODE_MESSAGE
        else:
            validate_password_strength(new_password, user)
            user.set_password(new_password)
            user.save(update_fields=["password"])
            PasswordResetCode.objects.filter(user=user, used_at__isnull=True).update(used_at=now)
            record_audit_event(
                action="password_reset.completed",
                target_type="user",
                target_id=user.id,
                actor=user,
                after={"email": user.email},
                request=request,
            )

    if error_message:
        raise DomainError(error_message)
    return user
