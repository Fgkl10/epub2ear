"""The converted books in library/: listing, reading, their files and download names, deleting."""
from __future__ import annotations

import re
import shutil
import zipfile
from collections.abc import Callable, Iterator
from pathlib import Path

from ..paths import DataPaths
from ..tts.build import LEFTOVER_SUFFIXES, remove_leftovers
from ..tts.manifest import NAME, OldFormat, book_folders, read_manifest
from .errors import Conflict, NotFound

ID_RE = re.compile(r"^[a-z0-9\-]{1,80}$")  # book and draft ids: they become folder names
_UNSAFE_NAME_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')
_MAX_NAME_BYTES = 200  # UTF-8 bytes, under the common 255-byte file name limit
_CHUNK = 256 * 1024


def _safe_name_part(text: str) -> str:
    """Text usable in a file name on Windows, macOS and Android: no reserved characters, one-line, trimmed."""
    text = " ".join(_UNSAFE_NAME_RE.sub(" ", text or "").split())
    return text.rstrip(". ")


def _file_name(stem: str, suffix: str) -> str:
    """stem + suffix within _MAX_NAME_BYTES: filesystems limit bytes (255 on ext4/f2fs), so trim whole characters."""
    budget = _MAX_NAME_BYTES - len(suffix.encode())
    if len(stem.encode()) > budget:
        while len(stem.encode()) > budget:
            stem = stem[:-1]
        stem = stem.rstrip(". -")  # no dangling " - " separator after the cut
    return stem + suffix


def _download_name(m: dict, name: str) -> str:
    """Library.download_name(), for a manifest that is already read."""
    book = _safe_name_part(m.get("title") or "")
    chapters = m["chapters"]
    numbers = [ch["number"] for ch in chapters]
    width = max(2, len(str(max([m.get("chapters_total") or 0, len(chapters), *numbers]))))
    stem = None
    for ch, number in zip(chapters, numbers, strict=False):
        if ch.get("audio") == name:
            parts = [book, f"Ch {number:0{width}d}", _safe_name_part(ch.get("title") or "")]
            stem = " - ".join(p for p in parts if p)
            break
    else:
        if book:
            stem = f"{book} - {_safe_name_part(Path(name).stem)}"
    return _file_name(stem, Path(name).suffix) if stem else name


class _Sink:
    """What ZipFile writes to: it keeps the bytes until they are taken. It can't seek, like a network connection."""

    def __init__(self) -> None:
        self._data = bytearray()

    def write(self, data: bytes) -> int:
        self._data += data
        return len(data)

    def flush(self) -> None:
        pass

    def take(self) -> bytes:
        data = bytes(self._data)
        self._data.clear()
        return data


def zip_stream(files: list[tuple[Path, str]]) -> Iterator[bytes]:
    """A zip of (file, name in the zip), piece by piece as it is made: no temporary file (D-074). Not compressed:
    the audio already is."""
    sink = _Sink()
    with zipfile.ZipFile(sink, "w", zipfile.ZIP_STORED) as z:  # type: ignore[call-overload]
        for path, name in files:
            info = zipfile.ZipInfo.from_file(path, name, strict_timestamps=False)
            with path.open("rb") as src, z.open(info, "w") as out:
                while chunk := src.read(_CHUNK):
                    out.write(chunk)
                    yield sink.take()
    yield sink.take()  # the zip's index, written on closing


def _opened(d: Path) -> dict:
    """The manifest of a book a client asked for. The server doesn't start with an old one (D-059), but one can be
    copied in while it runs."""
    try:
        return read_manifest(d)
    except OldFormat as e:
        raise Conflict(str(e)) from e


class Library:
    """busy_books: the ids of books being converted. The worker writes into their folders (D-038)."""

    def __init__(self, paths: DataPaths, busy_books: Callable[[], set[str]]) -> None:
        self.paths = paths
        self.root = paths.library
        self._busy_books = busy_books
        self._summaries: dict[str, tuple[tuple[int, int], dict]] = {}  # folder name -> (book.json's version, summary)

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
        """The book's manifest, or None if the book has not been converted yet, or its manifest can't be used."""
        try:
            return read_manifest(self.root / book_id)
        except (OSError, ValueError, OldFormat):
            return None

    def _summary(self, folder: Path) -> tuple[tuple[int, int], dict] | None:
        """(book.json's version, what books() takes from it). The whole file, with every sentence, is only read when
        its modification time or size has changed (D-077). None when it can't be used: read again next time."""
        try:
            st = (folder / NAME).stat()  # before reading: a file replaced meanwhile is read again next time
        except OSError:
            return None
        version = (st.st_mtime_ns, st.st_size)
        known = self._summaries.get(folder.name)
        if known is not None and known[0] == version:
            return known
        m = self.manifest(folder.name)
        if m is None:
            return None
        return version, {
            "id": m["id"], "title": m["title"], "author": m.get("author", ""), "cover": m.get("cover"),
            "voice": m.get("voice"), "complete": m.get("complete", False),
            "chapters": len(m["chapters"]), "chapters_total": m.get("chapters_total"),
            "duration_ms": m.get("duration_ms", 0), "created": m.get("created", 0),
        }

    def books(self) -> list[dict]:
        """The library list. `converting` and the size are worked out each time: they change without book.json."""
        books = []
        summaries = {}  # replaces the old ones in one step, which also drops the deleted books
        busy = self._busy_books()
        for d in book_folders(self.root):
            found = self._summary(d)
            if found is None:
                continue
            summaries[d.name] = found
            summary = found[1]
            size = sum(f.stat().st_size for f in d.iterdir()
                       if f.is_file() and not f.name.endswith(LEFTOVER_SUFFIXES))  # not a half-written chapter
            books.append({**summary, "converting": summary["id"] in busy, "size_bytes": size})
        self._summaries = summaries
        books.sort(key=lambda b: b["created"], reverse=True)
        return books

    def read(self, book_id: str) -> dict:
        """The book's manifest (book.json): chapters, their audio files and sentence timestamps."""
        return _opened(self._dir(book_id))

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
        return _download_name(_opened(f.parent), name)

    def download_files(self, book_id: str) -> tuple[str, list[tuple[Path, str]]]:
        """For downloading the whole book (D-074): the zip's name, and each file with its name in the zip, which is
        its download_name(). The chapters converted so far, then the cover. Raises Conflict rather than leave a
        chapter out."""
        d = self._dir(book_id)
        m = _opened(d)
        if not m["chapters"]:
            raise Conflict("This book has no converted chapters yet")
        paths = []
        for ch in m["chapters"]:
            try:
                paths.append(self.file(book_id, ch.get("audio") or ""))
            except NotFound as e:
                raise Conflict(f"The audio of chapter {ch['number']} is missing: convert it again") from e
        if m.get("cover") and (d / m["cover"]).is_file():
            paths.append(self.file(book_id, m["cover"]))
        names = [_download_name(m, p.name) for p in paths]
        if len({n.casefold() for n in names}) < len(names):  # a very long title: the chapter numbers were cut off
            names = [p.name for p in paths]
        title = _safe_name_part(m.get("title") or "") or book_id
        return _file_name(title, ".zip"), list(zip(paths, names, strict=True))

    def delete(self, book_id: str) -> None:
        d = self._dir(book_id)
        if book_id in self._busy_books():  # the worker is writing into the folder (D-038)
            raise Conflict("This book is being converted: cancel the conversion first")
        shutil.rmtree(d)
