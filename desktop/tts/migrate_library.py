"""Upgrade old book.json files once (D-059). Without --apply nothing is written. Stop the server first.

    python -m desktop.tts.migrate_library            # show what would change
    python -m desktop.tts.migrate_library --apply    # back up each book.json, then upgrade it

Only book.json is rewritten, never the audio. What an old file doesn't say isn't guessed: it becomes null. The
originals go to backups/book-json-v1/<book_id>/ in the data folder. Running it again is safe.
"""
from __future__ import annotations

import argparse
import io
import os
import re
import sys
from collections import Counter
from pathlib import Path

from ..paths import DataPaths
from .build import parse_chapter_spec
from .manifest import FORMAT, NAME, book_folders, is_old, load, write_manifest

BACKUPS = "book-json-v1"
_AUDIO_NAME_RE = re.compile(r"ch(\d{3,})\.m4a")


def chapter_number(chapter: dict, pos: int, manifest: dict) -> int:
    """A manifest chapter's 1-based number in the cleaned book. Books written before D-035 have no "number": for a
    full book the audio name holds the original index (empty chapters were skipped, so the position can be off);
    an old --chapters test folder named its audio by place in the selection, so the number comes from its spec
    when the spec selects exactly as many chapters as the folder holds, else from the position."""
    if chapter.get("number"):
        return int(chapter["number"])
    spec = manifest.get("chapter_selection")
    if not spec:
        m = _AUDIO_NAME_RE.fullmatch(chapter.get("audio") or "")
        return int(m.group(1)) + 1 if m else pos + 1
    try:
        selected = parse_chapter_spec(str(spec), 10**6)
    except ValueError:
        return pos + 1
    if len(selected) == len(manifest.get("chapters") or []):
        return selected[pos] + 1
    return pos + 1  # an empty chapter inside the selection was skipped: which one is unknown


def upgrade(manifest: dict, folder: Path) -> dict:
    """The manifest in the current format. Values that are already there stay as they are."""
    chapters = []
    for pos, chapter in enumerate(manifest["chapters"]):
        new = {**chapter, "number": chapter_number(chapter, pos, manifest)}
        try:
            st = (folder / chapter["audio"]).stat()
            size, updated = st.st_size, st.st_mtime_ns // 1_000_000
        except FileNotFoundError:
            size, updated = 0, 0
        # what the server sent for these books so far: any other value makes phones download the chapter again
        new.setdefault("size_bytes", size)
        new.setdefault("updated_ms", updated)
        for key in ("voice", "speed", "text_sha1"):  # the book's own voice is only the latest run's
            new.setdefault(key, None)
        chapters.append(new)
    upgraded = {"format": FORMAT, **manifest, "chapters": chapters}
    upgraded["format"] = FORMAT
    upgraded.setdefault("language", "en")  # as every reader took it: books before D-042 are English
    # a complete folder holds every chapter it should; for the others the total is unknown
    upgraded.setdefault("chapters_total", len(chapters) if manifest.get("complete") else None)
    return upgraded


def describe(old: dict, new: dict) -> str:
    """What was added, e.g. "format, language, size_bytes in 35 of 38 chapters"."""
    added = [k for k in new if k not in old or (k != "chapters" and new[k] != old[k])]
    counts = Counter(k for a, b in zip(old["chapters"], new["chapters"], strict=False)
                     for k in b if a.get(k, ...) != b[k])
    return ", ".join(added + [f"{k} in {n} of {len(new['chapters'])} chapters" for k, n in counts.items()])


def back_up(folder: Path, backups: Path) -> Path:
    """Copies book.json byte for byte. A backup is never replaced: a different one gets the next free name."""
    original = (folder / NAME).read_bytes()
    target_dir = backups / folder.name
    target_dir.mkdir(parents=True, exist_ok=True)
    target, n = target_dir / NAME, 2
    while target.exists():
        if target.read_bytes() == original:
            return target
        target, n = target_dir / f"book-{n}.json", n + 1
    tmp = target_dir / "backup.tmp"
    tmp.write_bytes(original)
    os.replace(tmp, target)
    if target.read_bytes() != original:
        raise OSError(f"the backup doesn't match: {target}")
    return target


def migrate(paths: DataPaths, apply: bool) -> bool:
    """Upgrades every old book, or only shows the changes. Returns False when a book couldn't be read or upgraded."""
    backups = paths.root / "backups" / BACKUPS
    print(f"Data folder: {paths.root}")
    found = failed = 0
    for folder in book_folders(paths.library):
        try:
            old = load(folder)
            if not is_old(old):
                continue
            found += 1
            new = upgrade(old, folder)
            print(f"{folder.name}: {describe(old, new)}")
            if apply:
                print(f"  backup: {back_up(folder, backups)}")
                write_manifest(folder, new)
        except Exception as e:  # noqa: BLE001 - one bad book must not stop the others
            failed += 1
            print(f"{folder.name}: NOT upgraded: {type(e).__name__}: {e}")
    if not found and not failed:
        print("Nothing to upgrade.")
    elif not apply:
        print(f"Dry run: nothing was written. {found} old book(s), {failed} problem(s). "
              "Stop the server, then run it again with --apply.")
    else:
        print(f"Done: {found} old book(s), {failed} problem(s).")
    return not failed


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Upgrade old book.json files. Stop the server first.")
    ap.add_argument("--apply", action="store_true", help="write the changes (default: only show them)")
    args = ap.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")  # a title the console can't show must not stop the run
    if not migrate(DataPaths.from_env(), args.apply):
        sys.exit(1)


if __name__ == "__main__":
    main()
