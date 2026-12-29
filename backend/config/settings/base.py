"""Base Django settings shared by every environment.

Environment-specific modules (development, test, production) import from this
module and override only what differs. Values are read from environment
variables, with safe local defaults for development.
"""

from pathlib import Path

import environ

# backend/ is three levels above this file: backend/config/settings/base.py
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DJANGO_ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    DJANGO_TIME_ZONE=(str, "Asia/Manila"),
    DB_ENGINE=(str, "django.db.backends.mysql"),
    DB_NAME=(str, "team_db"),
    DB_USER=(str, "team_db"),
    DB_PASSWORD=(str, ""),
    DB_HOST=(str, "127.0.0.1"),
    DB_PORT=(int, 3306),
    DB_CONN_MAX_AGE=(int, 0),
    DEFAULT_CURRENCY=(str, "PHP"),
    EMAIL_BACKEND=(str, "django.core.mail.backends.console.EmailBackend"),
    DEFAULT_FROM_EMAIL=(str, "no-reply@example.test"),
    EMAIL_FROM_NAME=(str, "Team"),
    BREVO_API_KEY=(str, ""),
    BREVO_API_URL=(str, "https://api.brevo.com/v3/smtp/email"),
    BREVO_SENDER_EMAIL=(str, ""),
    BREVO_TIMEOUT_SECONDS=(int, 10),
    PROJECT_REQUIREMENTS_EMAIL=(str, ""),
    PASSWORD_RESET_CODE_TTL_MINUTES=(int, 10),
    PASSWORD_RESET_MAX_ATTEMPTS=(int, 5),
    PUBLIC_FORM_BASE_URL=(str, "http://localhost:8000"),
    FRONTEND_FORM_BASE_URL=(str, "http://localhost:5173"),
    TASK_DUE_SOON_DAYS=(int, 2),
    DATABASE_URL=(str, ""),
    CORS_ALLOWED_ORIGINS=(list, []),
    DJANGO_LOG_LEVEL=(str, "INFO"),
    EMAIL_HOST=(str, ""),
    EMAIL_PORT=(int, 587),
    EMAIL_HOST_USER=(str, ""),
    EMAIL_HOST_PASSWORD=(str, ""),
    EMAIL_USE_TLS=(bool, True),
)

# Real environment variables take precedence over the local .env file.
environ.Env.read_env(BASE_DIR / ".env", overwrite=False)

SECRET_KEY = env(
    "DJANGO_SECRET_KEY",
    default="django-insecure-development-only-key-change-me",
)
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "apps.accounts",
    "apps.audit",
    "apps.clients",
    "apps.notifications",
    "apps.client_requests",
    "apps.projects",
    "apps.tasks",
    "apps.finance",
    "apps.portfolio",
    "apps.workspace",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "common.middleware.RequestIDMiddleware",
    "common.middleware.CORSHeadersMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


def _database_config() -> dict:
    """Prefer a full DATABASE_URL (for example Neon Postgres), else DB_* fields."""
    database_url = env("DATABASE_URL")
    if database_url:
        config = env.db_url_config(database_url)
        config["CONN_MAX_AGE"] = env("DB_CONN_MAX_AGE")
        config.setdefault("OPTIONS", {})
        if config["ENGINE"] == "django.db.backends.postgresql":
            config["CONN_HEALTH_CHECKS"] = True
        if config["ENGINE"] == "django.db.backends.mysql":
            config["OPTIONS"].setdefault("charset", "utf8mb4")
            config["OPTIONS"].setdefault("init_command", "SET sql_mode='STRICT_TRANS_TABLES'")
        return config
    config = {
        "ENGINE": env("DB_ENGINE"),
        "NAME": env("DB_NAME"),
        "USER": env("DB_USER"),
        "PASSWORD": env("DB_PASSWORD"),
        "HOST": env("DB_HOST"),
        "PORT": env("DB_PORT"),
        "CONN_MAX_AGE": env("DB_CONN_MAX_AGE"),
        "OPTIONS": {},
    }
    if config["ENGINE"] == "django.db.backends.mysql":
        config["OPTIONS"] = {
            "charset": "utf8mb4",
            "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
        }
    return config


DATABASES = {"default": _database_config()}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = env("DJANGO_TIME_ZONE")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "common.exceptions.domain_exception_handler",
    "DEFAULT_THROTTLE_RATES": {
        "auth": "30/minute",
        "public": "60/minute",
        "password_reset_request": "5/hour",
        "password_reset_confirm": "10/hour",
    },
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Team Client & Project Management API",
    "DESCRIPTION": "Internal operations API for the team. Product name is not finalized.",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}

EMAIL_BACKEND = env("EMAIL_BACKEND")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL")
EMAIL_FROM_NAME = env("EMAIL_FROM_NAME")
BREVO_API_KEY = env("BREVO_API_KEY")
BREVO_API_URL = env("BREVO_API_URL")
BREVO_SENDER_EMAIL = env("BREVO_SENDER_EMAIL")
BREVO_TIMEOUT_SECONDS = env("BREVO_TIMEOUT_SECONDS")
PROJECT_REQUIREMENTS_EMAIL = env("PROJECT_REQUIREMENTS_EMAIL")
PASSWORD_RESET_CODE_TTL_MINUTES = env("PASSWORD_RESET_CODE_TTL_MINUTES")
PASSWORD_RESET_MAX_ATTEMPTS = env("PASSWORD_RESET_MAX_ATTEMPTS")
DEFAULT_CURRENCY = env("DEFAULT_CURRENCY")
PUBLIC_FORM_BASE_URL = env("PUBLIC_FORM_BASE_URL")
FRONTEND_FORM_BASE_URL = env("FRONTEND_FORM_BASE_URL")
TASK_DUE_SOON_DAYS = env("TASK_DUE_SOON_DAYS")
CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "request_id": {"()": "common.request_logging.RequestIDLogFilter"},
    },
    "formatters": {
        "structured": {
            "format": ("%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s"),
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "filters": ["request_id"],
            "formatter": "structured",
        },
    },
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL")},
}

# SMTP host is optional. Development uses the console email backend. When an
# SMTP provider (for example Brevo) is configured later, set EMAIL_HOST and
# the credentials through environment variables only.
if env("EMAIL_HOST"):
    EMAIL_HOST = env("EMAIL_HOST")
    EMAIL_PORT = env("EMAIL_PORT")
    EMAIL_HOST_USER = env("EMAIL_HOST_USER")
    EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD")
    EMAIL_USE_TLS = env("EMAIL_USE_TLS")
