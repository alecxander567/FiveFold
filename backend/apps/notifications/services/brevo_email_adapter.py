"""Brevo transactional email HTTP adapter.

Sending uses Brevo's HTTP API with an API key. The adapter stays behind the
notifications email service so retry and outbox rules remain in one place.
"""

import json
import urllib.error
import urllib.request
from typing import Any

from django.conf import settings

ERROR_DETAIL_LIMIT = 300


class BrevoEmailError(Exception):
    """Raised when Brevo rejects an email or cannot be reached."""


def _sender() -> dict[str, str]:
    sender_email = (
        getattr(settings, "BREVO_SENDER_EMAIL", "") or settings.DEFAULT_FROM_EMAIL
    ).strip()
    sender_name = (getattr(settings, "EMAIL_FROM_NAME", "") or "Team").strip() or "Team"
    return {"email": sender_email, "name": sender_name}


def send_email(
    *,
    recipient_email: str,
    subject: str,
    body: str,
    html_body: str | None = None,
) -> None:
    """Send one email through the Brevo API (plain text, HTML, or both)."""
    api_key = (getattr(settings, "BREVO_API_KEY", "") or "").strip()
    if not api_key:
        raise BrevoEmailError("Brevo API key is not configured.")

    payload: dict[str, Any] = {
        "sender": _sender(),
        "to": [{"email": recipient_email}],
        "subject": subject,
        "textContent": body,
    }
    if html_body:
        payload["htmlContent"] = html_body
    request = urllib.request.Request(
        settings.BREVO_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "accept": "application/json",
            "content-type": "application/json",
            "api-key": api_key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=settings.BREVO_TIMEOUT_SECONDS) as response:
            if response.status not in (200, 201, 202):
                raise BrevoEmailError(f"Brevo returned HTTP {response.status}.")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:ERROR_DETAIL_LIMIT]
        raise BrevoEmailError(f"Brevo returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise BrevoEmailError(f"Could not reach Brevo: {exc.reason}") from exc
    except TimeoutError as exc:
        raise BrevoEmailError("Could not reach Brevo: request timed out.") from exc
