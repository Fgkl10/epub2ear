"""Smoke test with the real Kokoro and ffmpeg (D-065). Run by hand, never by pytest or CI:

    python -m tests.smoke            # one English chapter
    python -m tests.smoke --lang zh  # one Chinese chapter instead
    python -m tests.smoke --cpu      # without a GPU (slow)

It cleans and converts a made-up one-chapter book in a temporary folder, checks the result and deletes the folder. It
never touches the library, drafts or settings. Models come from the project's cache. What is missing is downloaded, as
in a normal conversion: the first English one can also install spaCy's en_core_web_sm into the venv.

Exit codes: 0 = passed, 1 = failed (an exception too), 77 = skipped: no PyTorch, or it can't use a GPU (without --cpu).
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from desktop.core.normalize import normalize
from desktop.core.parse import load_book
from desktop.paths import DataPaths
from desktop.tts.backend import Backend
from desktop.tts.build import build_book, plan_chapters
from desktop.tts.kokoro import KokoroBackend
from desktop.tts.manifest import read_manifest

PASSED, FAILED, SKIPPED = 0, 1, 77

# Made up for this script (D-014)
BOOKS = {
    "en": "Chapter 1\n\n"
          "The river ran quietly past the old mill while the morning light grew warmer. The miller got up early every "
          "day to look at the wheels.\n\n"
          "He said that the water remembers everything that has ever fallen into it. Nobody in the village believed "
          "him, but they all liked to listen.\n\n"
          "One evening the wheels stopped. The miller walked down to the river with a small lamp, and he waited there "
          "until the water began to move again.\n",
    "zh": "第一章 早晨\n\n"
          "河水静静地流过老磨坊，清晨的阳光渐渐变暖。老磨坊主每天都很早起床，去看看水车是否还在转动。\n\n"
          "他说水会记得一切落进去的东西。村里没有人相信他，但是大家都喜欢听他讲故事。\n\n"
          "有一天晚上，水车停了下来。老磨坊主提着一盏小灯走到河边，一直等到河水重新流动。\n",
}
# Characters read per second, with the pauses. Wide on purpose: they catch missing or endless speech, not a fast voice.
RATES = {"en": (6, 25), "zh": (2, 9)}
MIN_PEAK = 0.02  # of 1.0, in every sentence
MAX_DRIFT_MS = 200  # between book.json and the decoded audio: AAC pads the end
RATE = 24000  # what the audio is decoded to, whatever the engine made


def decode(path: Path) -> np.ndarray:
    """The audio as a player gets it: mono, at RATE."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH")
    out = subprocess.run([ffmpeg, "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(RATE), "-"],
                         capture_output=True)
    if out.returncode != 0:
        raise RuntimeError(f"ffmpeg can't decode {path.name}: {out.stderr.decode(errors='replace')}")
    return np.frombuffer(out.stdout, dtype="<f4")


def problems(folder: Path, lang: str, expected: list[str]) -> list[str]:
    """What is wrong with a converted one-chapter book. `expected`: its sentences. Sentences are named by number,
    because a Windows console can't always print Chinese."""
    book = read_manifest(folder)
    if not book["complete"] or len(book["chapters"]) != 1:
        return [f"expected one finished chapter: complete={book['complete']}, {len(book['chapters'])} chapters"]
    found = [] if book["language"] == lang else [f"the language is {book['language']}, not {lang}"]
    chapter = book["chapters"][0]
    sentences, duration = chapter["sentences"], chapter["duration_ms"]
    if not expected or [s["text"] for s in sentences] != expected:
        return [*found, "the sentences in book.json aren't the cleaned book's"]

    path = folder / chapter["audio"]
    if path.stat().st_size != chapter["size_bytes"]:
        found.append(f"size_bytes is {chapter['size_bytes']}, the file has {path.stat().st_size}")
    audio = decode(path)
    decoded = round(len(audio) * 1000 / RATE)
    if abs(decoded - duration) > MAX_DRIFT_MS:
        found.append(f"duration_ms is {duration}, the decoded audio has {decoded} ms")
    low, high = RATES[lang]
    rate = sum(map(len, expected)) * 1000 / max(decoded, 1)
    if not low <= rate <= high:
        found.append(f"{rate:.1f} characters per second, expected {low} to {high}")

    if sentences[0]["start_ms"] < 0 or sentences[-1]["end_ms"] != duration:
        found.append("the sentences don't span the chapter")
    for n, s in enumerate(sentences, 1):
        if s["start_ms"] >= s["end_ms"]:
            found.append(f"sentence {n} ends before it starts")
        if n < len(sentences) and s["end_ms"] != sentences[n]["start_ms"]:
            found.append(f"sentence {n} doesn't end where the next one starts")
        part = audio[max(s["start_ms"], 0) * RATE // 1000:max(s["end_ms"], 0) * RATE // 1000]
        if not part.size or float(np.abs(part).max()) < MIN_PEAK:
            found.append(f"sentence {n} is silent")
    return found


def convert(lang: str, backend: Backend, paths: DataPaths) -> tuple[Path, list[str]]:
    """Clean and convert the made-up book, like the command line. Returns its folder and the expected sentences."""
    source = paths.root / "smoke.txt"
    source.write_text(BOOKS[lang], encoding="utf-8")
    cleaned, _ = normalize(source)
    book = load_book(cleaned)
    expected = [s for chapter in plan_chapters(book, lang) for paragraph in chapter for s in paragraph]
    return build_book(cleaned, backend=backend, paths=paths), expected


def why_skipped(cpu: bool) -> str | None:
    """A broken PyTorch isn't a reason to skip: its error is shown, and the test fails. `cpu`: no GPU is needed."""
    try:
        import torch
    except ModuleNotFoundError as e:
        if e.name != "torch":
            raise
        return "PyTorch isn't installed"
    return None if cpu or torch.cuda.is_available() else "PyTorch can't use a GPU (--cpu runs it without one)"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tests.smoke",
                                 description="Convert a made-up one-chapter book with the real Kokoro and ffmpeg.")
    ap.add_argument("--lang", choices=list(BOOKS), default="en", help="the book's language (default: en)")
    ap.add_argument("--cpu", action="store_true", help="run on the CPU")
    args = ap.parse_args(argv)

    reason = why_skipped(args.cpu)
    if reason:
        print(f"SKIPPED: {reason}")
        return SKIPPED

    start = time.time()
    with tempfile.TemporaryDirectory(prefix="epub2ear-smoke-") as tmp:
        paths = DataPaths(Path(tmp).resolve())
        backend = KokoroBackend(paths, device="cpu" if args.cpu else "cuda")
        folder, expected = convert(args.lang, backend, paths)
        found = problems(folder, args.lang, expected)
        book = read_manifest(folder)
    for problem in found:
        print(f"- {problem}")
    print(f"{'FAILED' if found else 'PASSED'}: {args.lang}, {book['voice']} on {backend.device}, "
          f"{len(expected)} sentences, {book['duration_ms'] / 1000:.1f} s of audio in {time.time() - start:.0f} s")
    return FAILED if found else PASSED


if __name__ == "__main__":
    sys.exit(main())
