"""Production settings. Secrets and hostnames must come from the environment."""

from .base import *  # noqa: F403
from .base import env

DEBUG = False

# Required in production: fail fast rather than fall back to a development key.
SECRET_KEY = env("DJANGO_SECRET_KEY")


def _clean_host(value: str) -> str:
    """Turn a pasted URL or host value into a bare hostname."""
    value = value.strip()
    if "://" in value:
        value = value.split("://", 1)[1]
    return value.split("/", 1)[0].strip()


ALLOWED_HOSTS = [
    host
    for host in (_clean_host(item) for item in env.list("DJANGO_ALLOWED_HOSTS", default=[]))
    if host
]

# Render exposes the service hostname to the running instance.
_render_hostname = _clean_host(env("RENDER_EXTERNAL_HOSTNAME", default=""))
if _render_hostname and _render_hostname not in ALLOWED_HOSTS:
    ALLOWED_HOSTS = [*ALLOWED_HOSTS, _render_hostname]

# Serve static files (Django admin) through WhiteNoise on Render.
MIDDLEWARE = list(MIDDLEWARE)  # noqa: F405
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Cloudflare Pages proxy keeps requests same-origin, so Lax cookies work. Set
# DJANGO_SESSION_COOKIE_SAMESITE=None only if the browser calls the API
# directly from another site (cross-site cookies).
SESSION_COOKIE_SAMESITE = env("DJANGO_SESSION_COOKIE_SAMESITE", default="Lax")
CSRF_COOKIE_SAMESITE = env("DJANGO_CSRF_COOKIE_SAMESITE", default="Lax")


def _clean_origin(value: str) -> str:
    """Normalize a browser origin, adding https:// when the scheme is missing."""
    value = value.strip().rstrip("/")
    if not value:
        return ""
    if "://" not in value:
        value = f"https://{value}"
    return value


_csrf_origins = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])
CSRF_TRUSTED_ORIGINS = [
    origin for origin in (_clean_origin(item) for item in _csrf_origins) if origin
]
CORS_ALLOWED_ORIGINS = [
    origin
    for origin in (_clean_origin(item) for item in env.list("CORS_ALLOWED_ORIGINS", default=[]))
    if origin
]
