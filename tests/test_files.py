"""Replacing a file that is being read (D-058). IDs: BLD-xx in desktop/docs/test-cases.md."""
import json
import os
import threading

import pytest

from desktop.core import files
from tests.test_desktop import FakeTTS, _build, _four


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
    monkeypatch.setattr(files, "REPLACE_WAIT_S", 0.1)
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


@pytest.mark.skipif(os.name != "nt", reason="only Windows refuses to replace an open file")
def test_bld22_a_conversion_finishes_while_book_json_is_read(tmp_path, monkeypatch):
    """A real reader holds book.json open when the next conversion replaces it."""
    src = _four(tmp_path)
    out = _build(src, tmp_path / "lib", backend=FakeTTS(), chapters=[1], merge=True)
    manifest = out / "book.json"
    reader = open(manifest, encoding="utf-8")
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
    assert manifest in refused
    assert [c["number"] for c in json.loads(manifest.read_text(encoding="utf-8"))["chapters"]] == [1, 2]
