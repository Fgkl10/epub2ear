"""The converted books in library/: listing, reading, their files and download names, deleting."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Callable

from ..paths import DataPaths
from ..tts.build import LEFTOVER_SUFFIXES, chapter_number, remove_leftovers
from .errors import Conflict, NotFound

ID_RE = re.compile(r"^[a-z0-9\-]{1,80}$")  # book and draft ids: they become folder names
_UNSAFE_NAME_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')
_MAX_NAME_BYTES = 200  # UTF-8 bytes, under the common 255-byte file name limit


def _safe_name_part(text: str) -> str:
    """Text usable in a file name on Windows, macOS and Android: no reserved characters, one-line, trimmed."""
    text = " ".join(_UNSAFE_NAME_RE.sub(" ", text or "").split())
    return text.rstrip(". ")


def _read_manifest(d: Path) -> dict:
    return json.loads((d / "book.json").read_text(encoding="utf-8"))


class Library:
    """busy_books: the ids of books being converted. The worker writes into their folders (D-038)."""

    def __init__(self, paths: DataPaths, busy_books: Callable[[], set[str]]) -> None:
        self.paths = paths
        self.root = paths.library
        self._busy_books = busy_books

    def clean_leftovers(self) -> list[Path]:
        """At server start, before any worker runs: delete half-written chapter audio (*.tmp.m4a) and sentence-cache
        files (*.npy.tmp) that a Ctrl+C or crash left in library/ and cache/. Finished chapters and cached sentences
        stay, so an interrupted conversion still resumes. Assumes no other server uses the same data folder."""
        return remove_leftovers(self.root, self.paths.cache)

    def _dir(self, book_id: str) -> Path:
        if not ID_RE.match(book_id):
            raise NotFound("No such book")
        d = self.root / book_id
        if not (d / "book.json").exists():
            raise NotFound("No such book")
        return d

    def manifest_path(self, book_id: str) -> Path:
        return self.root / book_id / "book.json"

    def manifest(self, book_id: str) -> dict | None:
        """The book's manifest, or None if the book has not been converted yet."""
        try:
            return _read_manifest(self.root / book_id)
        except (OSError, json.JSONDecodeError):
            return None

    def books(self) -> list[dict]:
        books = []
        busy = self._busy_books()
        if self.root.exists():
            for d in self.root.iterdir():
                if not (d / "book.json").exists():
                    continue
                try:
                    m = _read_manifest(d)
                except (OSError, json.JSONDecodeError):
                    continue
                size = sum(f.stat().st_size for f in d.iterdir()
                           if f.is_file() and not f.name.endswith(LEFTOVER_SUFFIXES))  # not a half-written chapter
                books.append({
                    "id": m["id"], "title": m["title"], "author": m.get("author", ""), "cover": m.get("cover"),
                    "voice": m.get("voice"), "complete": m.get("complete", False),
                    "chapters": len(m["chapters"]), "chapters_total": m.get("chapters_total"),
                    "converting": m["id"] in busy, "duration_ms": m.get("duration_ms", 0),
                    "size_bytes": size, "created": m.get("created", 0),
                })
        books.sort(key=lambda b: b["created"], reverse=True)
        return books

    def read(self, book_id: str) -> dict:
        """The book's manifest (book.json): chapters, their audio files and sentence timestamps."""
        d = self._dir(book_id)
        m = _read_manifest(d)
        for pos, c in enumerate(m.get("chapters", [])):
            c["number"] = chapter_number(c, pos, m)  # books before D-035 have none
            if "size_bytes" not in c or "updated_ms" not in c:  # books before D-038: from the file itself
                try:
                    st = (d / c["audio"]).stat()
                    c.setdefault("size_bytes", st.st_size)
                    c.setdefault("updated_ms", st.st_mtime_ns // 1_000_000)
                except OSError:
                    c.setdefault("size_bytes", 0)
                    c.setdefault("updated_ms", 0)
        return m

    def file(self, book_id: str, name: str) -> Path:
        """One file of a book (chapter audio or cover); only plain names inside the book's folder."""
        d = self._dir(book_id)
        if not name or "/" in name or "\\" in name or name.startswith("."):
            raise NotFound("No such file")
        f = d / name
        if not f.is_file():
            raise NotFound("No such file")
        return f

    def download_name(self, book_id: str, name: str) -> str:
        """A readable file name for saving one of a book's files, e.g. "Book Title - Ch 01 - Chapter Title.m4a".

        Chapters keep their number in the cleaned book (D-035), padded to at least two digits, or to the width of the
        book's chapter count so a name doesn't change as more chapters are converted.
        Files that are not chapter audio (the cover) become "Book Title - cover.jpg". Falls back to the stored name.
        """
        f = self.file(book_id, name)
        m = _read_manifest(f.parent)
        book = _safe_name_part(m.get("title") or "")
        chapters = m.get("chapters") or []
        numbers = [chapter_number(ch, pos, m) for pos, ch in enumerate(chapters)]
        width = max(2, len(str(max([m.get("chapters_total") or 0, len(chapters), *numbers]))))
        stem = None
        for ch, number in zip(chapters, numbers):
            if ch.get("audio") == name:
                parts = [book, f"Ch {number:0{width}d}", _safe_name_part(ch.get("title") or "")]
                stem = " - ".join(p for p in parts if p)
                break
        else:
            if book:
                stem = f"{book} - {_safe_name_part(f.stem)}"
        if not stem:
            return name
        suffix = f.suffix
        budget = _MAX_NAME_BYTES - len(suffix.encode())
        if len(stem.encode()) > budget:  # trim whole characters; filesystems limit bytes (255 on ext4/f2fs)
            while len(stem.encode()) > budget:
                stem = stem[:-1]
            stem = stem.rstrip(". -")  # no dangling " - " separator after the cut
        return stem + suffix

    def delete(self, book_id: str) -> None:
        d = self._dir(book_id)
        if book_id in self._busy_books():  # the worker is writing into the folder (D-038)
            raise Conflict("This book is being converted: cancel the conversion first")
        shutil.rmtree(d)
