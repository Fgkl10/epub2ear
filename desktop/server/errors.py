"""What the server refuses. api.service_error answers with the HTTP status and {"detail", "code"} (D-057)."""
from __future__ import annotations

from .status import ErrorCode


class ServiceError(Exception):
    """A refusal the user can act on; `status` is the HTTP status and `code` what a client can check."""
    status = 400
    code = ErrorCode.INVALID


class Invalid(ServiceError):
    pass


class NotCleaned(Invalid):
    """An upload to convert as it is, but it isn't a cleaned book: clients offer to clean it."""
    code = ErrorCode.NOT_CLEANED


class NotPaired(ServiceError):
    status = 401
    code = ErrorCode.NOT_PAIRED


class NotFound(ServiceError):
    status = 404
    code = ErrorCode.NOT_FOUND


class Conflict(ServiceError):
    status = 409
    code = ErrorCode.CONFLICT


class TooLarge(ServiceError):
    status = 413
    code = ErrorCode.TOO_LARGE


class Unavailable(ServiceError):
    """A service the server depends on failed (Azure's voice list, D-048)."""
    status = 503
    code = ErrorCode.UNAVAILABLE
