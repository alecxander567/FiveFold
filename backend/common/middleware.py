"""Cross-cutting HTTP middleware: request IDs and optional CORS headers."""

import uuid

from django.conf import settings
from django.http import HttpResponse

from common.request_logging import reset_request_id, set_request_id

REQUEST_ID_HEADER = "X-Request-ID"
MAX_REQUEST_ID_LENGTH = 64


class RequestIDMiddleware:
    """Give every request an ID and return it in the response header.

    A valid incoming ``X-Request-ID`` is reused (bounded length); otherwise a
    new ID is generated. The ID is exposed as ``request.request_id`` and is
    included in log records and audit events.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = (request.headers.get(REQUEST_ID_HEADER) or "").strip()
        request_id = incoming[:MAX_REQUEST_ID_LENGTH] or uuid.uuid4().hex
        request.request_id = request_id
        token = set_request_id(request_id)
        try:
            response = self.get_response(request)
        finally:
            reset_request_id(token)
        response[REQUEST_ID_HEADER] = request_id
        return response


class CORSHeadersMiddleware:
    """Allow credentialed requests from explicitly configured origins only.

    Disabled when ``CORS_ALLOWED_ORIGINS`` is empty (the default). The frontend
    reverse proxy keeps requests same-origin, so CORS is optional in production.
    """

    ALLOWED_METHODS = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    ALLOWED_HEADERS = "Content-Type, X-CSRFToken, X-Request-ID, Authorization"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        allowed = {
            origin.rstrip("/")
            for origin in getattr(settings, "CORS_ALLOWED_ORIGINS", []) or []
            if origin
        }
        origin = (request.headers.get("Origin") or "").rstrip("/")
        if not origin or origin not in allowed:
            return self.get_response(request)

        if request.method == "OPTIONS" and request.headers.get("Access-Control-Request-Method"):
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        response["Access-Control-Allow-Origin"] = origin
        response["Access-Control-Allow-Credentials"] = "true"
        response["Access-Control-Allow-Methods"] = self.ALLOWED_METHODS
        response["Access-Control-Allow-Headers"] = self.ALLOWED_HEADERS
        response["Vary"] = "Origin"
        return response
