"""Settings used by the automated test suite."""

from .base import *  # noqa: F403
from .base import env

DEBUG = False

# Tests always use the local DB_* settings (MySQL in CI/local, or SQLite when
# overridden in the shell). Never create a test database on a remote Neon URL
# that may be present in a developer's .env file.
_test_config = {
    "ENGINE": env("DB_ENGINE"),
    "NAME": env("DB_NAME"),
    "USER": env("DB_USER"),
    "PASSWORD": env("DB_PASSWORD"),
    "HOST": env("DB_HOST"),
    "PORT": env("DB_PORT"),
    "CONN_MAX_AGE": env("DB_CONN_MAX_AGE"),
    "OPTIONS": {},
}
if _test_config["ENGINE"] == "django.db.backends.mysql":
    _test_config["OPTIONS"] = {
        "charset": "utf8mb4",
        "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
    }
DATABASES = {"default": _test_config}

CORS_ALLOWED_ORIGINS = []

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
