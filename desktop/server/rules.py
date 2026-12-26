"""The convert rules (D-057): what can be done with a draft or a job, where it is shown, and what a conversion starts
with. Pure functions. The API sends their results, and the write endpoints check with the same functions, so a button
a client shows and what the server accepts can't disagree.
"""
from __future__ import annotations

from ..tts.backend import Backend
from .status import DraftStage, DraftStatus, JobStatus

JOB_SHOWN_S = 600  # seconds a finished or cancelled job stays in the list, counted from when it was queued

_STAGES = {
    DraftStatus.CLEANING: DraftStage.CLEANING,
    DraftStatus.ERROR: DraftStage.CLEANING,
    DraftStatus.REVIEW: DraftStage.READY,
    DraftStatus.QUEUED: DraftStage.CONVERTING,
    DraftStatus.CONVERTING: DraftStage.CONVERTING,
    DraftStatus.DONE: DraftStage.CONVERTING,
}


# ---------------------------------------------------------------- drafts

def stage(status: str) -> DraftStage:
    """Still cleaning (or failed), ready to convert, or converting and converted (D-049)."""
    return _STAGES[DraftStatus(status)]


def default_chapters(count: int, converted: list[int], last: list[int] | None, status: str) -> list[int]:
    """The chapters (1-based) a conversion takes unless the user picks others: the ones not converted yet. After an
    interrupted or failed run (back in review, with a last approval), only the ones that run was doing."""
    resume = last if status == DraftStatus.REVIEW else None
    return [n for n in range(1, count + 1) if n not in converted and (resume is None or n in resume)]


def can_approve(status: str) -> bool:
    return status in (DraftStatus.REVIEW, DraftStatus.DONE)


def can_cancel_draft(status: str, job_id: str | None) -> bool:
    return status in (DraftStatus.QUEUED, DraftStatus.CONVERTING) and bool(job_id)


def can_discard(status: str) -> bool:
    return status in (DraftStatus.REVIEW, DraftStatus.DONE, DraftStatus.ERROR)


def draft_fields(draft: dict, converted: list[int]) -> dict:
    """What the API adds to a draft."""
    status = draft["status"]
    chapters = default_chapters(draft["chapters"], converted, draft.get("last_chapters"), status)
    return {
        "converted": converted,
        "stage": stage(status),
        "default_chapters": chapters,
        "actions": {
            "convert": status == DraftStatus.REVIEW and bool(chapters),
            "approve": can_approve(status),
            "cancel": can_cancel_draft(status, draft["job_id"]),
            "review": can_approve(status),
            "listen": status == DraftStatus.DONE and bool(draft["book_id"]),
            "discard": can_discard(status),
        },
    }


def pick_voice(backend: Backend, lang: str, prefer: list[str]) -> str:
    """The voice a picker shows for a language (D-078): the first of `prefer` that is offered and speaks it, else its
    default. "" when the engine has no voice (Piper before a download)."""
    return next((v for v in prefer if backend.voice_language(v) == lang), None) or backend.default_voice(lang)


def start_voice(backend: Backend, book_voice: str | None, lang: str) -> str | None:
    """The voice to add chapters to a library book with: the book's own (D-035), or its language's default when the
    book's voice isn't offered or speaks another language (D-043). None when there is no book yet, or no voice for its
    language: the client then asks for a voice with the ones it remembers (pick_voice)."""
    if not book_voice:
        return None
    try:
        return (pick_voice(backend, lang, [book_voice]) or None) if lang in backend.languages() else None
    except RuntimeError:  # a cloud backend's voice list can't be fetched (D-048): the draft can still be read
        return None


# ---------------------------------------------------------------- jobs

def job_active(status: str) -> bool:
    """Queued or running: it can be cancelled, and its book and voice are in use."""
    return status in (JobStatus.QUEUED, JobStatus.RUNNING)


def job_fields(job: dict, now: float) -> dict:
    """What the API adds to a job. A finished or cancelled one is shown for a while; a failed one stays."""
    ended = job["status"] in (JobStatus.DONE, JobStatus.CANCELLED)
    return {"visible": not ended or now - job["created"] < JOB_SHOWN_S,
            "actions": {"cancel": job_active(job["status"])}}
