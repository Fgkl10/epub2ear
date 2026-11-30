"""What the server refuses, and the HTTP status the API answers with (api.service_error)."""
from __future__ import annotations


class ServiceError(Exception):
    """A refusal the user can act on; `status` is the HTTP status the API answers with."""
    status = 400


class Invalid(ServiceError):
    status = 400


class NotFound(ServiceError):
    status = 404


class Conflict(ServiceError):
    status = 409


class Unavailable(ServiceError):
    """A service the server depends on failed (Azure's voice list, D-048)."""
    status = 503
