"""Drafts: uploaded books being cleaned, reviewed and approved for conversion (D-029).

Flow: upload -> clean (drafts/<id>/, its own worker) -> review -> approve -> convert (jobs.py) -> library/<book_id>/.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import threading
import time
import traceback
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import BinaryIO

from ..core.language import detect_language
from ..core.normalize import OCR_LANGS, OCR_MODES, normalize, write_std_epub
from ..core.parse import KINDLE_TYPES, Book, load_book
from ..ocr.scanned import read_scan
from ..paths import DataPaths
from ..tts.build import chapter_text_sha1, make_book_id, select_chapters
from .errors import Conflict, Invalid, NotCleaned, NotFound
from .jobs import Jobs
from .library import ID_RE, Library
from .rules import can_approve, can_cancel_draft, can_discard, draft_fields, start_voice
from .speech import Speech
from .status import DraftStatus, JobStatus
from .worker import Worker

CANCELLED_MESSAGE = "Cancelled: approve again to resume (finished chapters and sentences are kept)."
BOOK_TYPES = (".epub", *KINDLE_TYPES, ".pdf", ".txt")
STD = "book.std.epub"

_DRAFT_DEFAULTS = {
    "file": "", "source": "", "message": "", "done": 0, "total": 0, "auto": False, "voice": "",
    "speed": 1.0, "ocr": "auto", "ocr_lang": "en", "error": None, "created": 0, "chapters": 0, "checks": 0, "job_id": None,
    "book_id": None, "source_sha1": "", "last_chapters": None,
}


def _write_json(path: Path, data) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


class Drafts:
    """Each draft lives in <root>/<id>/ with the upload, book.std.epub, report.json and draft.json, so drafts survive
    a server restart. Nothing is read or written until start()."""

    def __init__(self, paths: DataPaths, speech: Speech, jobs: Jobs, library: Library) -> None:
        self.root = paths.drafts
        self.speech = speech
        self.jobs = jobs
        self.library = library
        self.drafts: dict[str, dict] = {}
        self.lock = threading.Lock()
        self._book_info: dict[str, tuple] = {}  # draft id -> library_state() cache
        # The last cleaned book parsed: one (key, book) tuple, replaced in one step, safe across request threads
        self._parsed: tuple[tuple[str, int], Book] | None = None
        self._worker = Worker(self._clean)
        jobs.subscribe(self._job_changed)

    def start(self) -> None:
        self._load()
        self._worker.start()

    def close(self, timeout: float) -> bool:
        """For tests: clean nothing more, and wait for the worker. Returns whether it has ended."""
        return self._worker.close(timeout)

    def _load(self) -> None:
        if not self.root.exists():
            return
        for d in self.root.iterdir():
            try:
                draft = json.loads((d / "draft.json").read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for key, value in _DRAFT_DEFAULTS.items():  # fields added since an older version wrote the file
                draft.setdefault(key, value)
            # Work that was running when the server stopped did not finish.
            if draft["status"] == DraftStatus.CLEANING:
                draft.update(status=DraftStatus.ERROR, message="Failed",
                             error="Interrupted by a server restart: upload the book again.")
            elif draft["status"] in (DraftStatus.QUEUED, DraftStatus.CONVERTING):
                draft.update(status=DraftStatus.REVIEW,
                             message="The server restarted before the conversion finished: "
                                     "approve again to resume (finished sentences are kept).")
            self.drafts[draft["id"]] = draft
            _write_json(d / "draft.json", draft)

    def _job_changed(self, job: dict) -> None:
        """A conversion started or ended: show it on its draft."""
        draft_id, status = job["draft_id"], job["status"]
        if not draft_id:
            return
        if status == JobStatus.RUNNING:
            self.update(draft_id, status=DraftStatus.CONVERTING, message="Converting")
        elif status == JobStatus.DONE:
            self.update(draft_id, status=DraftStatus.DONE, book_id=job["book_id"], message="Converted")
        elif status == JobStatus.CANCELLED:
            self.update(draft_id, status=DraftStatus.REVIEW, message=CANCELLED_MESSAGE)
        elif status == JobStatus.ERROR:
            self.update(draft_id, status=DraftStatus.REVIEW, error=job["error"], message="Conversion failed")

    def dir(self, draft_id: str) -> Path:
        if not ID_RE.match(draft_id) or draft_id not in self.drafts:
            raise NotFound("No such draft")
        return self.root / draft_id

    def get(self, draft_id: str) -> dict:
        self.dir(draft_id)
        return self.drafts[draft_id]

    def update(self, draft_id: str, **fields) -> None:
        with self.lock:
            draft = self.drafts.get(draft_id)
            if draft is None:  # discarded meanwhile
                return
            draft.update(fields)
            if (self.root / draft_id).exists():
                _write_json(self.root / draft_id / "draft.json", draft)

    def busy_scans(self) -> set[str]:
        """The scan languages of the books being cleaned now: their OCR may not be deleted (D-055)."""
        with self.lock:
            return {d["ocr_lang"] for d in self.drafts.values()
                    if d["status"] == DraftStatus.CLEANING and d.get("ocr_lang")}

    def create(self, upload: BinaryIO, filename: str, auto: bool = False, voice: str | None = None,
               speed: float = 1.0, ocr: str = "auto", ocr_lang: str = "en") -> dict:
        """Upload a book to clean. auto=True converts right after cleaning, with no review stop.
        ocr (PDF only): auto, always or never (D-030); ocr_lang: the scan's language, en or zh (D-054).
        voice None: the English default (a Chinese book then gets the Chinese default at approval)."""
        # "" when the backend has no voice yet (Piper, D-050)
        voice = voice or self.speech.backend().default_voice("en")
        self.speech.check_options(voice, speed, convert=auto)
        if ocr not in OCR_MODES:
            raise Invalid(f"OCR must be one of {', '.join(OCR_MODES)}")
        if ocr_lang not in OCR_LANGS:
            raise Invalid(f"OCR language must be one of {', '.join(OCR_LANGS)}")
        if Path(filename).suffix.lower() not in BOOK_TYPES:
            raise Invalid("Upload an .epub, .azw3, .mobi, .pdf or .txt file")
        draft_id = uuid.uuid4().hex[:12]
        d = self.root / draft_id
        d.mkdir(parents=True)
        # Keep the file's own name: a TXT or PDF without metadata takes its title from it. The stem is capped
        # so long download names (200+ chars) stay under Windows' 260-character path limit.
        safe = Path(re.sub(r"[^A-Za-z0-9._ -]+", "_", filename).lstrip(". "))
        source = d / (safe.stem[:80].rstrip(" .") + safe.suffix.lower())
        if source.name in (STD, "draft.json", "report.json", "edited.epub") or not source.stem:
            source = d / ("book" + Path(filename).suffix.lower())
        with source.open("wb") as out:
            shutil.copyfileobj(upload, out)
        draft = {
            "id": draft_id, "file": filename, "source": source.name,
            "status": DraftStatus.CLEANING, "message": "Waiting",
            "done": 0, "total": 0, "auto": auto, "voice": voice, "speed": speed, "ocr": ocr, "ocr_lang": ocr_lang,
            "error": None,
            "created": time.time(), "chapters": 0, "checks": 0, "job_id": None, "book_id": None,
            "source_sha1": hashlib.sha1(source.read_bytes()).hexdigest(),
        }
        with self.lock:
            self.drafts[draft_id] = draft
            _write_json(d / "draft.json", draft)
        self._worker.put(draft_id)
        return draft

    def create_cleaned(self, upload: BinaryIO, filename: str, voice: str | None = None, speed: float = 1.0) -> dict:
        """A book already cleaned (CLI, or edited in Sigil): no cleaning step, straight to conversion (D-030)."""
        voice = voice or self.speech.backend().default_voice("en")
        self.speech.check_options(voice, speed)
        draft_id = uuid.uuid4().hex[:12]
        d = self.root / draft_id
        d.mkdir(parents=True)
        with (d / STD).open("wb") as out:
            shutil.copyfileobj(upload, out)
        try:
            book = load_book(d / STD) if Path(filename).suffix.lower() == ".epub" else None
        except Exception:  # noqa: BLE001 - unreadable: refused below
            book = None
        if book is None or not book.normalized:
            shutil.rmtree(d, ignore_errors=True)
            raise NotCleaned("Not a cleaned book (.std.epub): clean it on the Clean page first.")
        draft = {
            "id": draft_id, "file": filename, "source": STD,
            "status": DraftStatus.REVIEW, "message": "Uploaded cleaned book",
            "done": 0, "total": 0, "auto": True, "voice": voice, "speed": speed, "ocr": "auto", "ocr_lang": "en",
            "error": None,
            "created": time.time(), "chapters": 0, "checks": 0, "job_id": None, "book_id": None,
            # the original book's hash, so the library id and sentence cache match a cleaning on this server
            "source_sha1": book.source_hash or hashlib.sha1((d / STD).read_bytes()).hexdigest(),
        }
        with self.lock:
            self.drafts[draft_id] = draft
            _write_json(d / "draft.json", draft)
        self.set_report(draft_id, {
            "source": filename, "method": "uploaded cleaned book: converted as it is",
            "language": detect_language(book) or "en",
            "chapters": [[c.title, len(c.text)] for c in book.chapters],
            "removed": [], "unconfirmed": [], "notes": [], "checks": []})
        self.approve(draft_id, voice, speed)
        return draft

    def public(self) -> list[dict]:
        with self.lock:
            drafts = [dict(d) for d in sorted(self.drafts.values(), key=lambda d: d["created"], reverse=True)]
        return [{**d, **draft_fields(d, self.library_state(d["id"])[0])} for d in drafts]

    def detail(self, draft_id: str) -> dict:
        """The draft plus its cleaning report (None until cleaned) and what a conversion starts with."""
        with self.lock:
            draft = dict(self.get(draft_id))  # a copy: every field below is worked out from the same status
        report = self.report(draft_id) if draft["status"] != DraftStatus.CLEANING and draft["chapters"] else None
        converted: list[int] = []
        book_voice = book_speed = voice = None
        if report is not None:
            converted, book_voice, book_speed = self.library_state(draft_id)
            if book_voice:
                voice = start_voice(self.speech.backend(), book_voice, report.get("language") or "en")
        return {**draft, **draft_fields(draft, converted), "report": report,
                "book_voice": book_voice, "book_speed": book_speed, "start_voice": voice, "start_speed": book_speed}

    def library_state(self, draft_id: str) -> tuple[list[int], str | None, float | None]:
        """(chapters of this cleaned book already in its library book, that book's voice, its speed). A chapter edited
        since it was converted doesn't count. A null hash means it isn't known (D-059): that chapter counts.
        Cached per draft by the cleaned file's and book.json's mtimes: the draft list asks every 2 s."""
        draft = self.drafts.get(draft_id)
        std = self.root / draft_id / STD
        if not draft or not draft["chapters"] or draft["status"] == DraftStatus.CLEANING or not std.exists():
            return [], None, None
        std_key = std.stat().st_mtime_ns
        cached = self._book_info.get(draft_id)
        if cached is None or cached[0] != std_key:  # parse the cleaned book once per version
            book = load_book(std)
            cached = (std_key, make_book_id(book, std), [chapter_text_sha1(c.text) for c in book.chapters], None)
        _, book_id, hashes, last = cached
        manifest = self.library.manifest_path(book_id)
        man_key = manifest.stat().st_mtime_ns if manifest.exists() else None
        if last is None or last[0] != man_key:
            m = self.library.manifest(book_id) if man_key is not None else None
            converted, voice, speed = [], None, None
            if m is not None:
                voice, speed = m.get("voice"), m.get("speed")
                for c in m["chapters"]:
                    n = c["number"]
                    if 1 <= n <= len(hashes) and c["text_sha1"] in (None, hashes[n - 1]):
                        converted.append(n)
            elif man_key is not None:  # unreadable now: only the parsed book is kept, so the next call reads it again
                self._book_info[draft_id] = (std_key, book_id, hashes, None)
                return [], None, None
            last = (man_key, (sorted(set(converted)), voice, speed))
        self._book_info[draft_id] = (std_key, book_id, hashes, last)
        return last[1]

    def cancel(self, draft_id: str) -> dict:
        """Stop this draft's conversion (queued or running); the draft goes back to review."""
        draft = self.get(draft_id)
        if not can_cancel_draft(draft["status"], draft["job_id"]):
            raise Conflict(f"Nothing to cancel: the draft is {draft['status']}")
        return self.jobs.cancel(draft["job_id"])

    def report(self, draft_id: str) -> dict:
        try:
            return json.loads((self.dir(draft_id) / "report.json").read_text(encoding="utf-8"))
        except OSError:
            raise Conflict("This book is not cleaned yet") from None

    def set_report(self, draft_id: str, report: dict) -> None:
        _write_json(self.root / draft_id / "report.json", report)
        self.update(draft_id, chapters=len(report["chapters"]), checks=len(report["checks"]))

    def std_path(self, draft_id: str) -> tuple[Path, str]:
        """The cleaned book and the name to download it as."""
        path = self.dir(draft_id) / STD
        if not path.exists():
            raise Conflict("This book is not cleaned yet")
        stem = Path(self.get(draft_id)["file"]).stem.removesuffix(".std")
        return path, f"{stem}.std.epub"

    def _std_book(self, draft_id: str) -> Book:
        """The draft's cleaned book, parsed once per version of the file."""
        path, _ = self.std_path(draft_id)
        key = (str(path), path.stat().st_mtime_ns)
        parsed = self._parsed
        if parsed is None or parsed[0] != key:
            parsed = self._parsed = (key, load_book(path))
        return parsed[1]

    def chapter(self, draft_id: str, n: int) -> dict:
        book = self._std_book(draft_id)
        if not 0 <= n < len(book.chapters):
            raise NotFound("No such chapter")
        ch = book.chapters[n]
        return {"index": n, "title": ch.title, "paragraphs": [p for p in ch.text.split("\n") if p.strip()]}

    def replace_std(self, draft_id: str, upload: BinaryIO) -> int:
        """Replace the cleaned book with a version edited in Sigil. Rewritten with the draft's source hash, so the
        markers survive an editor that drops them and the book keeps its id (and its sentence cache)."""
        draft = self.get(draft_id)
        if draft["status"] not in (DraftStatus.REVIEW, DraftStatus.DONE, DraftStatus.ERROR) or not draft["chapters"]:
            raise Conflict(f"Cannot replace the book while it is {draft['status']}")
        d = self.dir(draft_id)
        tmp = d / "edited.epub"
        with tmp.open("wb") as out:
            shutil.copyfileobj(upload, out)
        try:
            book = load_book(tmp)
        except Exception as e:  # noqa: BLE001 - any unreadable upload is the user's to fix
            raise Invalid(f"Could not read that EPUB: {e}") from None
        finally:
            tmp.unlink(missing_ok=True)
        write_std_epub(book, d / STD, draft["source_sha1"])
        report = self.report(draft_id)
        report["chapters"] = [[c.title, len(c.text)] for c in book.chapters]
        report["notes"].append(f"edited .std.epub uploaded ({time.strftime('%Y-%m-%d %H:%M')}): the chapters above "
                               "are the edited ones; the removed list is from the first cleaning")
        self.set_report(draft_id, report)
        self.update(draft_id, status=DraftStatus.REVIEW, error=None, message="Edited version ready for review",
                    last_chapters=None)
        return len(book.chapters)

    def approve(self, draft_id: str, voice: str | None = None, speed: float | None = None,
                chapters: list[int] | None = None) -> dict:
        """Queue the cleaned book for conversion; voice and speed default to the ones chosen at upload.
        chapters: 1-based numbers to convert into the book's library entry (D-035); None, or a list of them all,
        converts them all."""
        draft = self.get(draft_id)
        backend = self.speech.backend()
        if not voice and draft["voice"] in backend.voice_ids():
            voice = draft["voice"]  # the upload's voice, unless that backend or model is no longer in use
        speed = speed or draft["speed"]
        self.speech.check_options(voice, speed)
        if not can_approve(draft["status"]):
            raise Conflict(f"Cannot convert a draft that is {draft['status']}")
        book = self._std_book(draft_id)
        try:
            if len(select_chapters(chapters, len(book.chapters))) == len(book.chapters):
                chapters = None  # saved the same way, whichever way the client says "all"
        except ValueError as e:
            raise Invalid(str(e)) from None
        std = self.root / draft_id / STD
        book_id = make_book_id(book, std)  # known now, so the library can say "converting"
        # A voice in another language than the book's (picked at upload, before the language was known) gives way
        # to that language's default voice (D-043).
        lang = (self.report(draft_id) or {}).get("language") or detect_language(book) or "en"
        if lang not in backend.languages():
            raise Invalid(f"{backend.name} can't read this book's language")
        picked = backend.voice_for(voice, lang) if voice else backend.default_voice(lang)
        message = "Waiting to convert" if picked == voice or not voice else \
            f"Waiting to convert, with {picked}: {voice} does not speak this book's language"
        job = self.jobs.make(std, draft["file"], picked, speed, draft_id=draft_id, chapters=chapters, book_id=book_id)
        # Before submit(): the worker may start the job at once, and its "converting" must not be overwritten by this.
        self.update(draft_id, status=DraftStatus.QUEUED, voice=picked, speed=speed, job_id=job["id"], error=None,
                    message=message, book_id=book_id, last_chapters=chapters)
        self.jobs.submit(job)
        return job

    def delete(self, draft_id: str) -> None:
        d = self.dir(draft_id)
        if not can_discard(self.drafts[draft_id]["status"]):
            raise Conflict("Wait until cleaning or converting has finished")
        with self.lock:
            del self.drafts[draft_id]
        shutil.rmtree(d, ignore_errors=True)

    def _clean(self, draft_id: str) -> None:
        draft = self.drafts.get(draft_id)
        if draft is None:
            return
        d = self.root / draft_id

        def progress(done: int, total: int) -> None:
            self.update(draft_id, done=done, total=total, message=f"Reading scanned pages {done}/{total}")

        try:
            self.update(draft_id, message="Cleaning the book")
            _std, report = normalize(d / draft["source"], d / STD, progress=progress,
                                     ocr=draft.get("ocr", "auto"), ocr_lang=draft.get("ocr_lang", "en"),
                                     read_scan=read_scan)
            self.set_report(draft_id, asdict(report))
            self.update(draft_id, status=DraftStatus.REVIEW, message="Ready for review")
            if draft["auto"]:
                self.approve(draft_id, draft["voice"], draft["speed"])
        except Exception as e:  # noqa: BLE001 - report any failure to the client
            traceback.print_exc()
            self.update(draft_id, status=DraftStatus.ERROR, error=str(e), message="Failed")
