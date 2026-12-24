"""Domain exceptions raised by services and the DRF exception handler.

Services raise these exceptions instead of HTTP/DRF exceptions. The handler
maps them to consistent JSON error responses.
"""

from typing import Any

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class DomainError(Exception):
    """Base class for business-rule failures."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "The request cannot be completed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class PermissionDeniedError(DomainError):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "You do not have permission to perform this action."


class NotFoundError(DomainError):
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "The requested record was not found."


class ConflictError(DomainError):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The request conflicts with the current state of the record."


class LinkUnavailableError(DomainError):
    """Raised when a public form link is expired, revoked, or used up."""

    status_code = status.HTTP_410_GONE
    default_detail = "This form link is no longer available."


def domain_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, DomainError):
        return Response({"detail": exc.detail}, status=exc.status_code)
    return drf_exception_handler(exc, context)
