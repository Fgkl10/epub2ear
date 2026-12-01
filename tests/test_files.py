"""Replacing a file that is being read, and reading one that is being replaced (D-058, D-059).
IDs: BLD-xx in desktop/docs/test-cases.md."""
import json
import os
import threading
import time
from pathlib import Path

import pytest

from desktop.core import files
from desktop.tts import manifest
from tests.test_desktop import FakeTTS, _build, _four
from tests.test_server import STORY, V1, _upload, _wait, api  # noqa: F401 - api is a fixture


@pytest.fixture
def pair(tmp_path):
    tmp, target = tmp_path / "book.tmp", tmp_path / "book.json"
    tmp.write_text("new", encoding="utf-8")
    target.write_text("old", encoding="utf-8")
    return tmp, target


def _deny(monkeypatch, times):
    """os.replace() is refused the first `times` times. Returns the list of calls."""
    real, calls = os.replace, []

    def fake(src, dst):
        calls.append(dst)
        if len(calls) <= times:
            raise PermissionError(13, "Access is denied", str(dst))
        real(src, dst)

    monkeypatch.setattr(files.os, "replace", fake)
    return calls


def test_bld22_replace_waits_for_a_reader(pair, monkeypatch):
    tmp, target = pair
    calls = _deny(monkeypatch, 2)
    files.replace_file(tmp, target)
    assert len(calls) == 3
    assert target.read_text(encoding="utf-8") == "new" and not tmp.exists()


def test_bld22_replace_gives_up_and_keeps_the_old_file(pair, monkeypatch):
    tmp, target = pair
    monkeypatch.setattr(files, "WAIT_S", 0.1)
    calls = _deny(monkeypatch, 10_000)
    with pytest.raises(PermissionError):
        files.replace_file(tmp, target)
    assert len(calls) > 1
    assert target.read_text(encoding="utf-8") == "old"


def test_bld22_other_errors_are_not_tried_again(pair, monkeypatch):
    tmp, target = pair
    calls = []

    def fake(src, dst):
        calls.append(dst)
        raise FileNotFoundError(2, "No such file", str(src))

    monkeypatch.setattr(files.os, "replace", fake)
    with pytest.raises(FileNotFoundError):
        files.replace_file(tmp, target)
    assert len(calls) == 1


def _deny_reads(monkeypatch, times):
    """Path.read_text() of a book.json is refused the first `times` times. Returns the list of calls."""
    real, calls = Path.read_text, []

    def fake(self, *args, **kw):
        if self.name == "book.json":
            calls.append(self)
            if len(calls) <= times:
                raise PermissionError(13, "Permission denied", str(self))
        return real(self, *args, **kw)

    monkeypatch.setattr(Path, "read_text", fake)
    return calls


def test_bld23_reading_waits_for_a_replacement(pair, monkeypatch):
    _, target = pair
    calls = _deny_reads(monkeypatch, 2)
    assert files.read_text(target) == "old" and len(calls) == 3
    monkeypatch.setattr(files, "WAIT_S", 0.1)
    calls = _deny_reads(monkeypatch, 10_000)
    with pytest.raises(PermissionError):
        files.read_text(target)
    assert len(calls) > 1
    with pytest.raises(FileNotFoundError):  # raised at once
        files.read_text(target.with_name("missing.json"))


def test_bld23_a_read_that_failed_is_not_kept(api, monkeypatch):  # noqa: F811
    """The draft list keeps what it read until book.json changes. A read that failed isn't an answer to keep."""
    draft_id = _upload(api, "story.txt", STORY.encode())
    _wait(api, draft_id, "review")
    assert api.post(f"{V1}/drafts/{draft_id}/approve", json={}).status_code == 200
    target = api.ctx.paths.library / _wait(api, draft_id, "done")["book_id"] / "book.json"
    st = target.stat()
    os.utime(target, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))  # changed: it has to be read again
    with monkeypatch.context() as m:
        m.setattr(files, "WAIT_S", 0)
        _deny_reads(m, 10_000)
        assert api.ctx.drafts.library_state(draft_id) == ([], None, None)
    converted, voice, _ = api.ctx.drafts.library_state(draft_id)
    assert converted and voice == "af_heart"


@pytest.mark.skipif(os.name != "nt", reason="only Windows denies a read during a replacement")
def test_bld23_every_read_works_while_the_file_is_replaced(tmp_path):
    folder = tmp_path / "a-book"
    folder.mkdir()
    book = {"format": manifest.FORMAT, "chapters": [{"title": "x" * 100}] * 50}
    manifest.write_manifest(folder, book)
    stop, failed = threading.Event(), []

    def write():
        try:
            while not stop.is_set():
                manifest.write_manifest(folder, book)
        except OSError as e:
            failed.append(e)

    writer = threading.Thread(target=write)
    writer.start()
    try:
        end = time.monotonic() + 1.5
        while time.monotonic() < end:
            assert manifest.read_manifest(folder) == book
    finally:
        stop.set()
        writer.join()
    assert not failed


@pytest.mark.skipif(os.name != "nt", reason="only Windows refuses to replace an open file")
def test_bld22_a_conversion_finishes_while_book_json_is_read(tmp_path, monkeypatch):
    """A real reader holds book.json open when the next conversion replaces it."""
    src = _four(tmp_path)
    out = _build(src, tmp_path / "lib", backend=FakeTTS(), chapters=[1], merge=True)
    target = out / "book.json"
    reader = open(target, encoding="utf-8")
    real, refused = os.replace, []

    def watched(a, b):
        try:
            real(a, b)
        except PermissionError:
            if not refused:  # the reader finishes a moment after the first refusal
                threading.Timer(0.1, reader.close).start()
            refused.append(b)
            raise

    monkeypatch.setattr(files.os, "replace", watched)
    try:
        _build(src, tmp_path / "lib", backend=FakeTTS(), chapters=[2], merge=True)
    finally:
        reader.close()
    assert target in refused
    assert [c["number"] for c in json.loads(target.read_text(encoding="utf-8"))["chapters"]] == [1, 2]
