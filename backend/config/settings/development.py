"""Local development settings (MySQL by default)."""

from .base import *  # noqa: F403
from .base import env

DEBUG = env.bool("DJANGO_DEBUG", default=True)

# The Vite dev server runs on a different port, so its origin must be trusted
# for CSRF-protected session requests.
CSRF_TRUSTED_ORIGINS = env.list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    default=["http://localhost:5173", "http://127.0.0.1:5173"],
)

# Console email is the default in development; see .env.example.
EMAIL_BACKEND = env("EMAIL_BACKEND")
