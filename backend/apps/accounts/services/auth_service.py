"""Account authentication and registration services."""

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction

from apps.accounts.models import MemberProfile, User
from common.exceptions import DomainError


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_password_strength(password: str, user: User | None = None) -> None:
    try:
        validate_password(password, user)
    except DjangoValidationError as exc:
        raise DomainError(" ".join(exc.messages)) from exc


def register_account(
    *,
    email: str,
    password: str,
    first_name: str = "",
    last_name: str = "",
    display_name: str = "",
) -> User:
    """Create a member account with a pending profile.

    The account can log in and submit a join request, but team endpoints stay
    locked until an Administrator or Co-Administrator approves it.
    """
    email = normalize_email(email)
    if User.objects.filter(email=email).exists():
        raise DomainError("An account with this email already exists.")
    validate_password_strength(password)

    with transaction.atomic():
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            role=User.Role.MEMBER,
        )
        MemberProfile.objects.create(
            user=user,
            display_name=display_name or user.get_full_name(),
            approval_status=MemberProfile.ApprovalStatus.PENDING,
        )
    return user


def authenticate_user(*, email: str, password: str) -> User:
    user = authenticate(username=normalize_email(email), password=password)
    if user is None:
        raise DomainError("Invalid email or password.")
    return user
