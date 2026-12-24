"""Settings used by the automated test suite."""

from .base import *  # noqa: F403

DEBUG = False

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
# Tests must not send real email through Brevo or to a real address from .env.
BREVO_API_KEY = ""
PROJECT_REQUIREMENTS_EMAIL = ""

REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {
        "auth": None,
        "public": None,
        "password_reset_request": None,
        "password_reset_confirm": None,
    },
}
