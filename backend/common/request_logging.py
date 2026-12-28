"""Request-scoped logging context.

The middleware stores a request ID in a context variable so log records can
include it without passing the request object around. Only the ID is logged;
request bodies and headers are never logged.
"""

import contextvars
import logging

_request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")


def set_request_id(request_id: str):
    """Set the current request ID and return the reset token."""
    return _request_id_var.set(request_id or "-")


def reset_request_id(token) -> None:
    """Restore the previous request ID."""
    _request_id_var.reset(token)


def get_request_id() -> str:
    return _request_id_var.get()


class RequestIDLogFilter(logging.Filter):
    """Attach the active request ID to every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True
