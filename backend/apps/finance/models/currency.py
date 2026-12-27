from django.conf import settings


def default_currency_code() -> str:
    """Return the configured default currency code."""
    return (getattr(settings, "DEFAULT_CURRENCY", "PHP") or "PHP").upper()[:3]
