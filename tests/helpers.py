"""What several test files share: fake speech, conversions into a temp folder, and the server's API steps.
The `api` fixture is in conftest.py."""
import io
import json
import time
import zipfile
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from desktop.paths import DataPaths
from desktop.server.app import create_app
from desktop.server.context import AppContext
from desktop.tts import build
from desktop.tts.kokoro import SAMPLE_RATE, KokoroBackend

V1 = "/api/v1"
EN = ("The river ran quietly past the old mill while the morning light grew warmer. The old miller got up "
      "early every day to look at the wheels, and he said that the water remembers everything that has ever "
      "fallen into it. ")
HU = ("A kis malom mellett csendesen folyt a folyó, és a reggeli fény lassan melegebb lett. Az öreg molnár "
      "minden nap korán kelt, hogy megnézze a kerekeket. Azt mondta, a víz mindig emlékszik arra, ami "
      "beleesett. ")
STORY = ("Chapter 1\n\nIt was a dark night. The wind howled loudly over the hills.\n\n"
         "Chapter 2\n\nMorning came at last. Everyone was relieved to see the sun.\n\n" + EN * 3)
FOUR = "".join(f"Chapter {n}\n\nWord {n} came first. Then word {n} again.\n\n" for n in range(1, 5))
AUDIO = bytes(range(256)) * 8  # 2 KB standing in for a chapter's .m4a


class FakeTTS(KokoroBackend):
    """The Kokoro backend's voices and cache keys, with a flat 10 ms of audio per character instead of the model."""

    def __init__(self, paths: DataPaths | None = None):
        super().__init__(paths or DataPaths.from_env())  # conftest's empty data folder: no saved settings

    def synth(self, text, voice="af_heart", speed=1.0):
        return np.full(len(text) * SAMPLE_RATE // 100, 0.1, dtype=np.float32)


class CountingTTS(FakeTTS):
    def __init__(self, fail_after=None):
        super().__init__()
        self.calls, self.voices_used, self.fail_after = [], set(), fail_after

    def synth(self, text, voice="af_heart", speed=1.0):
        if self.fail_after is not None and len(self.calls) >= self.fail_after:
            raise KeyboardInterrupt  # like Ctrl+C in the middle of a chapter
        self.calls.append(text)
        self.voices_used.add(voice)
        return super().synth(text, voice, speed)


class RecordingTTS(FakeTTS):
    """The shared backend, with every (voice, text) it was asked for recorded."""

    def __init__(self, paths):
        super().__init__(paths)
        self.calls = []

    def synth(self, text, voice="af_heart", speed=1.0):
        self.calls.append((voice, text))
        return super().synth(text, voice, speed)


def build_into(src, lib: Path, *args, **kw) -> Path:
    """build_book into `lib`, with the data folder (its sentence cache) next to it."""
    return build.build_book(src, lib, *args, paths=DataPaths(lib.parent), **kw)


def four_chapters(tmp_path):
    src = tmp_path / "four.txt"
    src.write_text(FOUR, encoding="utf-8")
    return src


class Client(TestClient):
    """A client of a server of its own. `with` starts the server's workers (without it, the app doesn't start)."""

    def __init__(self, ctx: AppContext, **kw):
        super().__init__(create_app(ctx), **kw)
        self.ctx = ctx


def upload_draft(api, name, data, **form):
    r = api.post(f"{V1}/drafts", files={"file": (name, data)}, data={k: str(v).lower() for k, v in form.items()})
    assert r.status_code == 200, r.text
    return r.json()["draft_id"]


def wait_draft(api, draft_id, *statuses, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        d = api.get(f"{V1}/drafts/{draft_id}").json()
        if d["status"] in statuses:
            return d
        time.sleep(0.05)
    raise AssertionError(f"draft stayed {d['status']}: {d['message']} {d['error']}")


def approve_draft(api, draft_id, **body):
    r = api.post(f"{V1}/drafts/{draft_id}/approve", json=body)
    assert r.status_code == 200, r.text
    return wait_draft(api, draft_id, "done", "review")


def write_book(api, book_id: str, title: str, chapter_titles: list[str]) -> Path:
    d = api.ctx.paths.library / book_id
    d.mkdir(parents=True)
    chapters = []
    for i, t in enumerate(chapter_titles):
        (d / f"ch{i:03d}.m4a").write_bytes(AUDIO)
        chapters.append({"index": i, "number": i + 1, "title": t, "audio": f"ch{i:03d}.m4a", "duration_ms": 1,
                         "size_bytes": len(AUDIO), "updated_ms": 1, "text_sha1": None, "sentences": []})
    (d / "book.json").write_text(json.dumps({"format": 2, "id": book_id, "title": title, "chapters": chapters}),
                                 encoding="utf-8")
    return d


def rename_first_chapter(epub_bytes: bytes, new_title: str) -> bytes:
    """What an edit in Sigil looks like: one chapter renamed in its heading and the navigation, markers dropped."""
    src, out = zipfile.ZipFile(io.BytesIO(epub_bytes)), io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for info in src.infolist():
            data = src.read(info)
            if info.filename.endswith((".xhtml", ".html", ".ncx")):
                data = data.replace(b"Chapter 1", new_title.encode())
            if info.filename.endswith(".opf"):
                data = data.replace(b"ebook-audio:", b"x-dropped:")  # an editor that drops our markers
            z.writestr(info, data)
    return out.getvalue()
