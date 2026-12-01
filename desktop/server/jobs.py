"""The conversion queue and its worker. It knows nothing about drafts: it tells its listeners what happened."""
from __future__ import annotations

import threading
import time
import traceback
import uuid
from collections.abc import Callable
from pathlib import Path

from ..paths import DataPaths
from ..tts.build import Cancelled, build_book
from .errors import Conflict, NotFound
from .rules import job_active, job_fields
from .speech import Speech
from .status import JobStatus
from .worker import Worker

AWAKE_AFTER_S = 30 * 60  # the PC stays awake this long after the last job, so a phone can fetch the chapters (D-070)


class Jobs:
    def __init__(self, paths: DataPaths, speech: Speech) -> None:
        self.paths = paths
        self.speech = speech
        self.jobs: dict[str, dict] = {}
        self.lock = threading.Lock()
        self._listeners: list[Callable[[dict], None]] = []
        self._worker = Worker(self._convert, linger_s=AWAKE_AFTER_S)

    def start(self) -> None:
        self._worker.start()

    def close(self, timeout: float) -> bool:
        """For tests: stop the running conversion at its next sentence, start no other, and wait for the worker.
        Returns whether it has ended."""
        with self.lock:
            for job in self.jobs.values():
                if job_active(job["status"]) and "_cancel" in job:
                    job["_cancel"].set()
        return self._worker.close(timeout)

    def subscribe(self, listener: Callable[[dict], None]) -> None:
        """Call listener(job) each time a job starts, ends or is cancelled. Always called without the lock held, so
        a listener may take its own lock or call back in here."""
        self._listeners.append(listener)

    def _changed(self, job: dict) -> None:
        with self.lock:
            public = self._public(job)
        for listener in self._listeners:
            listener(public)

    @staticmethod
    def make(path: Path, filename: str, voice: str, speed: float, draft_id: str | None = None,
             chapters: list[int] | None = None, book_id: str | None = None) -> dict:
        """A new job that isn't queued yet: the caller can save its id before submit() lets the worker have it."""
        return {
            "id": uuid.uuid4().hex[:12], "file": filename, "voice": voice, "speed": speed,
            "status": JobStatus.QUEUED, "done": 0, "total": 0, "message": "Waiting", "book_id": book_id,
            "error": None, "created": time.time(), "draft_id": draft_id, "chapters": chapters, "_path": str(path),
            "_cancel": threading.Event(),
        }

    def submit(self, job: dict) -> None:
        with self.lock:
            self.jobs[job["id"]] = job
        self._worker.put(job["id"])

    @staticmethod
    def _public(job: dict) -> dict:
        public = {k: v for k, v in job.items() if not k.startswith("_")}
        return {**public, **job_fields(public, time.time())}

    def public(self) -> list[dict]:
        with self.lock:
            return [self._public(j) for j in sorted(self.jobs.values(), key=lambda j: j["created"], reverse=True)]

    def get(self, job_id: str) -> dict:
        with self.lock:
            job = self.jobs.get(job_id)
            if job is None:
                raise NotFound("No such job")
            return self._public(job)

    def busy(self) -> bool:
        """A conversion is queued or running."""
        with self.lock:
            return any(job_active(j["status"]) for j in self.jobs.values())

    def busy_books(self) -> set[str]:
        """Library ids of books with a conversion queued or running."""
        with self.lock:
            return {j["book_id"] for j in self.jobs.values() if job_active(j["status"]) and j["book_id"]}

    def busy_voices(self) -> set[str]:
        """Voices that a queued or running conversion reads with."""
        with self.lock:
            return {j["voice"] for j in self.jobs.values() if job_active(j["status"])}

    def cancel(self, job_id: str) -> dict:
        """Stop a conversion. Queued: it never starts. Running: it stops at the next sentence (build_book's cancel
        event). The server and the loaded model keep going; approving the draft again resumes from the finished
        chapters and cached sentences (D-038)."""
        with self.lock:
            job = self.jobs.get(job_id)
            if job is None:
                raise NotFound("No such job")
            if not job_active(job["status"]):
                raise Conflict(f"This conversion has already ended ({job['status']})")
            before_start = job["status"] == JobStatus.QUEUED
            if before_start:
                job.update(status=JobStatus.CANCELLED, message="Cancelled before it started")
            else:
                job["_cancel"].set()
                job["message"] = "Cancelling…"
            public = self._public(job)
        if before_start:
            self._changed(job)
        return public

    def _convert(self, job_id: str) -> None:
        job = self.jobs[job_id]
        with self.lock:
            if job["status"] == JobStatus.CANCELLED:  # cancelled while it waited in the queue
                return
            job["status"] = JobStatus.RUNNING
        self._changed(job)

        def progress(done: int, total: int, msg: str) -> None:
            job.update(done=done, total=total, message=msg)

        try:
            # The job gets the cleaned .std.epub the user approved (D-029).
            job["message"] = "Loading TTS model"
            out = build_book(job["_path"], None, job["voice"], job["speed"], progress, self.speech.backend(),
                             chapters=job["chapters"], merge=True, cancel=job["_cancel"], paths=self.paths)
            job.update(status=JobStatus.DONE, book_id=out.name, message="Done")
        except Cancelled:
            job.update(status=JobStatus.CANCELLED, message="Cancelled")
        except Exception as e:  # noqa: BLE001 - report any failure to the client
            traceback.print_exc()
            job.update(status=JobStatus.ERROR, error=str(e), message="Failed")
        self._changed(job)
