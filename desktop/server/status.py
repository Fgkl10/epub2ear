"""Every status, stage and error code the API sends (D-057). The page (app.js) and the Android app (Statuses.kt) mirror
the ones they use; tests/test_rules.py compares them with these."""
from __future__ import annotations

from enum import Enum


class _Text(str, Enum):
    """Behaves like its value. (Python 3.11's StrEnum does the same; the project supports 3.10.)"""
    __str__ = str.__str__  # the same text in an f-string on every Python version
    __hash__ = str.__hash__  # Enum hashes the name: "review" would not be found in {DraftStatus.REVIEW}


class DraftStatus(_Text):
    CLEANING = "cleaning"
    REVIEW = "review"
    QUEUED = "queued"
    CONVERTING = "converting"
    DONE = "done"
    ERROR = "error"


class DraftStage(_Text):
    """The list a draft is shown in (D-049)."""
    CLEANING = "cleaning"
    READY = "ready"
    CONVERTING = "converting"


class JobStatus(_Text):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    ERROR = "error"
    CANCELLED = "cancelled"


class ErrorCode(_Text):
    """Why a request was refused. Each kind of refusal has a general code; one gets its own code when a client has to
    tell it apart. Clients never match the English message."""
    INVALID = "invalid"
    NOT_FOUND = "not_found"
    CONFLICT = "conflict"
    TOO_LARGE = "too_large"
    UNAVAILABLE = "unavailable"
    NOT_PAIRED = "not_paired"
    NOT_CLEANED = "not_cleaned"
