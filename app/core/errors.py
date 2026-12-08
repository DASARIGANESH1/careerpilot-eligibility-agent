"""Sanitized error types and HTTP exception mapping.

Stack traces and raw internal state are never exposed to API consumers.
Every public error is converted into a generic, controlled message.
"""
from __future__ import annotations

from typing import Any


class CareerPilotError(Exception):
    """Base class for all expected application errors."""

    #: Generic, safe-to-disclose message shown to API consumers.
    public_message: str = "Request could not be processed."
    #: HTTP status code mapped by the FastAPI exception handler.
    http_status: int = 400

    def __init__(self, public_message: str | None = None, *, http_status: int | None = None) -> None:
        if public_message is not None:
            self.public_message = public_message
        if http_status is not None:
            self.http_status = http_status
        super().__init__(self.public_message)

    def to_dict(self) -> dict[str, Any]:
        """Return a sanitized dict suitable for JSON responses.

        Note: internal details are intentionally excluded.
        """
        return {
            "error": self.__class__.__name__,
            "message": self.public_message,
        }


class RequestTooLargeError(CareerPilotError):
    """Raised when the request body exceeds the configured size limit."""

    public_message = "Request body exceeds the maximum permitted size."
    http_status = 413


class MalformedPayloadError(CareerPilotError):
    """Raised when the JSON payload cannot be parsed or fails schema validation."""

    public_message = "Request payload is malformed or violates the input schema."
    http_status = 422


class WorkflowIntegrityError(CareerPilotError):
    """Raised when the workflow invariant is violated (e.g., response before verify)."""

    public_message = "Internal workflow integrity check failed."
    http_status = 500


class UnsupportedRestrictionError(CareerPilotError):
    """Raised when an unsupported mandatory restriction is encountered.

    This is *not* raised to the API surface; it is converted into a
    NEEDS_REVIEW decision with an UNSUPPORTED_RESTRICTION reason code.
    """

    public_message = "Unsupported mandatory restriction encountered."
    http_status = 200  # business decision, not an HTTP error
