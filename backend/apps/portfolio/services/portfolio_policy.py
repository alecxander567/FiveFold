"""Shared portfolio authorization and validation rules."""

from typing import Any

from apps.accounts.models import User
from apps.portfolio.models import ShowcaseStatus
from common.exceptions import DomainError, PermissionDeniedError

TEAM_ADMIN_ROLES = (User.Role.ADMIN, User.Role.CO_ADMIN)
MAX_TAG_VALUES = 20
MAX_TAG_LENGTH = 40
EDITABLE_STATUSES = (
    ShowcaseStatus.DRAFT,
    ShowcaseStatus.REJECTED,
    ShowcaseStatus.UNPUBLISHED,
)
SUBMITTABLE_STATUSES = EDITABLE_STATUSES


def assert_team_admin(actor: User | None, action: str = "manage portfolio publishing") -> None:
    if actor is None or not actor.is_active or actor.role not in TEAM_ADMIN_ROLES:
        raise PermissionDeniedError(f"Only an Administrator or Co-Administrator can {action}.")


def clean_text(
    value: Any,
    label: str,
    *,
    max_length: int | None = None,
    required: bool = False,
) -> str:
    text = (value or "").strip() if isinstance(value, str) or value is None else str(value).strip()
    if required and not text:
        raise DomainError(f"{label} is required.")
    if max_length is not None and len(text) > max_length:
        raise DomainError(f"{label} can have at most {max_length} characters.")
    return text


def normalize_tags(value: Any, label: str = "Technology tags") -> list[str]:
    """Validate and de-duplicate a list of short public tag strings."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise DomainError(f"{label} must be a list of text values.")
    seen: set[str] = set()
    tags: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise DomainError(f"{label} must contain only text values.")
        tag = " ".join(item.split())
        if not tag:
            continue
        if len(tag) > MAX_TAG_LENGTH:
            raise DomainError(
                f"Each value in {label.lower()} can have at most {MAX_TAG_LENGTH} characters."
            )
        key = tag.casefold()
        if key in seen:
            continue
        seen.add(key)
        tags.append(tag)
    if len(tags) > MAX_TAG_VALUES:
        raise DomainError(f"{label} can have at most {MAX_TAG_VALUES} values.")
    return tags
