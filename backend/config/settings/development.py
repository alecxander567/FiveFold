"""Local development settings (MySQL by default)."""

from .base import *  # noqa: F403
from .base import env

DEBUG = env.bool("DJANGO_DEBUG", default=True)

# Console email is the default in development; see .env.example.
EMAIL_BACKEND = env("EMAIL_BACKEND")
