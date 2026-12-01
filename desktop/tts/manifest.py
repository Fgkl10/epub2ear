"""book.json: reading and writing a converted book's manifest. One format only (D-059); migrate_library.py upgrades
older files."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from ..core.files import read_text, replace_file

NAME = "book.json"
FORMAT = 2
MIGRATE_COMMAND = subprocess.list2cmdline([sys.executable, "-m", f"{__package__}.migrate_library"])


class OldFormat(Exception):
    """A book.json from before FORMAT."""

    def __init__(self, folder: Path) -> None:
        super().__init__(f"{folder.name} is in an old format. Stop the server, then upgrade the library with: "
                         f"{MIGRATE_COMMAND}")


def load(folder: Path) -> dict:
    """The manifest as it is, in any format. Raises OSError, or ValueError when it isn't a manifest."""
    manifest = json.loads(read_text(folder / NAME))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("chapters"), list):
        raise ValueError(f"not a manifest: {folder / NAME}")
    return manifest


def is_old(manifest: dict) -> bool:
    number = manifest.get("format")
    return not isinstance(number, int) or number < FORMAT


def read_manifest(folder: Path) -> dict:
    """The manifest in the current format. Raises as load() does, and OldFormat."""
    manifest = load(folder)
    if is_old(manifest):
        raise OldFormat(folder)
    return manifest


def write_manifest(folder: Path, manifest: dict) -> None:
    """Atomic. The server may be reading the file (D-058)."""
    path = folder / NAME
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    replace_file(tmp, path)


def book_folders(library: Path) -> list[Path]:
    return sorted(d for d in library.iterdir() if (d / NAME).is_file()) if library.is_dir() else []


def old_books(library: Path) -> list[str]:
    """The ids of the books to upgrade. A damaged book.json isn't one: the library skips it."""
    found = []
    for folder in book_folders(library):
        try:
            if is_old(load(folder)):
                found.append(folder.name)
        except (OSError, ValueError):
            pass
    return found
