"""Settings used by the automated test suite."""

import os
from pathlib import Path

# Decide before base.py loads backend/.env. Local development has a .env file
# (or explicit DB_* environment variables). CI has neither, and the PostgreSQL
# job provides DATABASE_URL only.
_env_file = Path(__file__).resolve().parents[2] / ".env"
_use_db_fields = "DB_ENGINE" in os.environ or _env_file.exists()

from .base import *  # noqa: E402, F403
from .base import _database_config, env  # noqa: E402

DEBUG = False

# Tests use the local DB_* settings when they are configured (MySQL by default,
# or SQLite when overridden in the shell). Otherwise use DATABASE_URL so the
# PostgreSQL CI job can run the suite against its service container. This also
# keeps developer tests away from a remote DATABASE_URL in a .env file.
if _use_db_fields:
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
else:
    DATABASES = {"default": _database_config()}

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
