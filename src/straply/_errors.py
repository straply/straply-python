from __future__ import annotations

from typing import Any, Optional


class StraplyError(Exception):
    """Base class for every error raised by the Straply client."""


class APIError(StraplyError):
    """The API answered with an error status.

    ``status`` is the HTTP status, ``code`` the machine-readable error code
    (for example ``invalid_api_key`` or ``geographic_filter_required``) and
    ``message`` the human-readable explanation from the API.
    """

    def __init__(self, status: int, code: Optional[str], message: str, body: Any = None):
        super().__init__(f"{status} {code or 'error'}: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.body = body


class AuthenticationError(APIError):
    """401/403: the API key is missing, wrong, inactive, or lacks access."""


class NotFoundError(APIError):
    """404: no property, market, or route matches."""


class RateLimitError(APIError):
    """429: too many requests. ``retry_after`` is in seconds when the API sends it."""

    def __init__(self, *args: Any, retry_after: Optional[float] = None, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.retry_after = retry_after
