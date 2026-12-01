"""The one-time upgrade of old book.json files (D-059). IDs: MIG-xx in desktop/docs/test-cases.md."""
import json
import os
import subprocess
import sys

import pytest

from desktop import PROJECT
from desktop.paths import DataPaths
from desktop.server.library import Library
from desktop.tts import migrate_library
from desktop.tts.manifest import FORMAT, NAME, old_books, read_manifest
from desktop.tts.migrate_library import chapter_number, main, migrate
from tests.test_server import STORY, V1, _upload, _wait, api  # noqa: F401 - api is a fixture

WHEN_NS = 1_795_742_204_494_987_600  # a file time with parts of a millisecond


def _chapter(audio, title="One", **extra):
    return {"index": 0, "title": title, "audio": audio, "duration_ms": 5, "sentences": [
        {"i": 0, "p": 0, "text": "“Hello” — 你好.", "start_ms": 300, "end_ms": 5}], **extra}


def _book(root, book_id, chapters, **extra):
    """Writes an old book: each chapter's audio is 10 bytes longer than the one before."""
    folder = root / "library" / book_id
    folder.mkdir(parents=True)
    for i, c in enumerate(chapters):
        c["index"] = i
        (folder / c["audio"]).write_bytes(b"a" * 10 * (i + 1))
        os.utime(folder / c["audio"], ns=(WHEN_NS, WHEN_NS + i * 1_000_000_000))
    old = {"id": book_id, "title": "A Book", "author": None, "voice": "af_heart", "speed": 1.1, "complete": True,
           "chapter_selection": None, "created": 5, "duration_ms": 5, "chapters": chapters, **extra}
    (folder / NAME).write_bytes(json.dumps(old, ensure_ascii=False, indent=1).encode())
    return folder


def _state(root):
    return {f.relative_to(root).as_posix(): (f.read_bytes(), f.stat().st_mtime_ns)
            for f in root.rglob("*") if f.is_file()}


def _backup(root, book_id, name=NAME):
    return root / "backups" / "book-json-v1" / book_id / name


def test_mig01_numbers():
    old = [_chapter(f"ch{n - 1:03d}.m4a") for n in (1, 3, 4)]  # a full book whose empty chapter 2 was skipped

    def numbers(chapters, spec=None):
        return [chapter_number(c, i, {"chapter_selection": spec, "chapters": chapters}) for i, c in enumerate(chapters)]

    assert numbers(old) == [1, 3, 4]
    assert numbers([_chapter("other.m4a")]) == [1]
    assert numbers([_chapter("ch000.m4a", number=7)]) == [7]
    # an old --chapters test folder named its audio by place in the selection
    assert numbers([_chapter("ch000.m4a")], "1") == [1]
    assert numbers([_chapter("ch000.m4a")], "4") == [4]
    assert numbers(old, "2-4") == [2, 3, 4]
    assert numbers(old, "2-5") == [1, 2, 3]  # one was skipped, which one is unknown: the position
    assert numbers(old, "bad") == [1, 2, 3]


@pytest.mark.parametrize("spec, number", [("1", 1), ("4", 4)])
def test_mig02_a_test_folder_gets_every_field(tmp_path, spec, number):
    folder = _book(tmp_path, f"a-book-0123abcd-ch{spec}", [_chapter("ch000.m4a")], chapter_selection=spec)
    old = json.loads((folder / NAME).read_text(encoding="utf-8"))
    assert old_books(tmp_path / "library") == [folder.name]
    assert migrate(DataPaths(tmp_path), apply=True)
    new = read_manifest(folder)
    chapter = {**old["chapters"][0], "number": number, "size_bytes": 10, "updated_ms": WHEN_NS // 1_000_000,
               "voice": None, "speed": None, "text_sha1": None}
    assert new == {**old, "format": FORMAT, "language": "en", "chapters_total": 1, "chapters": [chapter]}
    assert old_books(tmp_path / "library") == []


def test_mig03_only_what_is_missing_is_added(tmp_path):
    """A mixed book: chapter 1 is from before D-038, chapter 2 was converted later. Chapter 3's audio is gone."""
    known = {"number": 2, "size_bytes": 999, "updated_ms": 123, "voice": "bf_emma", "speed": 0.9, "text_sha1": "ab"}
    folder = _book(tmp_path, "mixed-0123abcd",
                   [_chapter("ch000.m4a", number=1), _chapter("ch001.m4a", **known),
                    _chapter("ch002.m4a", number=3)],
                   complete=False, language="zh", chapters_total=9)
    (folder / "ch002.m4a").unlink()
    partial = _book(tmp_path, "partial-0123abcd", [_chapter("ch000.m4a")], complete=False)
    assert migrate(DataPaths(tmp_path), apply=True)
    m = read_manifest(folder)
    assert (m["language"], m["chapters_total"]) == ("zh", 9)
    one, two, three = m["chapters"]
    assert (one["size_bytes"], one["updated_ms"]) == (10, WHEN_NS // 1_000_000)
    assert one["voice"] is one["speed"] is one["text_sha1"] is None  # the book's voice is only the latest run's
    assert {k: two[k] for k in known} == known
    assert (three["size_bytes"], three["updated_ms"]) == (0, 0)
    assert read_manifest(partial)["chapters_total"] is None  # an incomplete book's total isn't known


def test_mig04_a_dry_run_writes_nothing(tmp_path, capsys):
    _book(tmp_path, "a-book-0123abcd", [_chapter("ch000.m4a"), _chapter("ch001.m4a", number=2)])
    before = _state(tmp_path)
    assert migrate(DataPaths(tmp_path), apply=False)
    assert _state(tmp_path) == before and not (tmp_path / "backups").exists()
    out = capsys.readouterr().out
    assert f"Data folder: {tmp_path}" in out and "Dry run: nothing was written" in out
    assert "format, language, chapters_total, number in 1 of 2 chapters, size_bytes in 2 of 2 chapters" in out


def test_mig05_backups_and_running_it_again(tmp_path, capsys):
    folder = _book(tmp_path, "a-book-0123abcd", [_chapter("ch000.m4a"), _chapter("ch001.m4a")])
    before = _state(tmp_path)
    original = (folder / NAME).read_bytes()
    assert migrate(DataPaths(tmp_path), apply=True)
    assert _backup(tmp_path, folder.name).read_bytes() == original
    after = _state(tmp_path)
    audio = [k for k in before if k.endswith(".m4a")]
    assert len(audio) == 2 and all(after[k] == before[k] for k in audio)  # same bytes and file times
    assert sorted(set(after) - set(before)) == [f"backups/book-json-v1/{folder.name}/book.json"]  # no .tmp left

    capsys.readouterr()
    assert migrate(DataPaths(tmp_path), apply=True)
    assert _state(tmp_path) == after and "Nothing to upgrade" in capsys.readouterr().out

    (folder / NAME).write_bytes(original)  # put back from the backup: the same backup is enough
    assert migrate(DataPaths(tmp_path), apply=True)
    assert [f.name for f in _backup(tmp_path, folder.name).parent.iterdir()] == [NAME]

    other = original.replace(b"A Book", b"B Book")  # another old file, such as one an older version wrote
    (folder / NAME).write_bytes(other)
    assert migrate(DataPaths(tmp_path), apply=True)
    assert _backup(tmp_path, folder.name).read_bytes() == original  # never replaced
    assert _backup(tmp_path, folder.name, "book-2.json").read_bytes() == other


def test_mig06_a_failed_backup_leaves_the_book_alone(tmp_path, monkeypatch, capsys):
    folder = _book(tmp_path, "a-book-0123abcd", [_chapter("ch000.m4a")])
    original = (folder / NAME).read_bytes()

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(migrate_library, "back_up", fail)
    assert migrate(DataPaths(tmp_path), apply=True) is False
    assert (folder / NAME).read_bytes() == original
    assert "NOT upgraded: OSError: disk full" in capsys.readouterr().out


def test_mig07_a_damaged_book_is_reported_and_the_others_upgraded(tmp_path, monkeypatch, capsys):
    """Through main(), which reads EPUB2EAR_DATA and exits with 1."""
    monkeypatch.setenv("EPUB2EAR_DATA", str(tmp_path))
    good = _book(tmp_path, "good-0123abcd", [_chapter("ch000.m4a")])
    bad = tmp_path / "library" / "bad-0123abcd"
    bad.mkdir()
    (bad / NAME).write_text('{"id": "ba', encoding="utf-8")
    for args in ([], ["--apply"]):
        with pytest.raises(SystemExit) as stopped:
            main(args)
        assert stopped.value.code == 1
        assert "bad-0123abcd: NOT upgraded: JSONDecodeError" in capsys.readouterr().out
        assert (read_manifest(good)["format"] == FORMAT) if args else (old_books(good.parent) == [good.name])
    assert (bad / NAME).read_text(encoding="utf-8") == '{"id": "ba'


def test_mig08_phones_see_the_same_versions(tmp_path):
    """What the server sent for an old book was worked out from its files; any other value would make phones
    download the chapters again."""
    folder = _book(tmp_path, "a-book-0123abcd", [_chapter("ch000.m4a"), _chapter("ch002.m4a")])
    expected = []
    for n, audio in ((1, "ch000.m4a"), (3, "ch002.m4a")):
        st = (folder / audio).stat()
        expected.append((n, audio, st.st_size, st.st_mtime_ns // 1_000_000))
    assert migrate(DataPaths(tmp_path), apply=True)
    library = Library(DataPaths(tmp_path), lambda: set())
    served = library.read(folder.name)["chapters"]
    assert [(c["number"], c["audio"], c["size_bytes"], c["updated_ms"]) for c in served] == expected
    assert [b["id"] for b in library.books()] == [folder.name]
    assert library.download_name(folder.name, "ch002.m4a") == "A Book - Ch 03 - One.m4a"


def test_mig10_the_draft_says_why_an_old_book_gets_no_chapters(api):  # noqa: F811
    """An old book put in the library while the server runs (D-059)."""
    draft_id = _upload(api, "story.txt", STORY.encode())
    _wait(api, draft_id, "review")
    assert api.post(f"{V1}/drafts/{draft_id}/approve", json={}).status_code == 200
    target = api.ctx.paths.library / _wait(api, draft_id, "done")["book_id"] / NAME
    old = json.loads(target.read_text(encoding="utf-8"))
    del old["format"]
    target.write_text(json.dumps(old), encoding="utf-8")
    before = {f: f.read_bytes() for f in target.parent.iterdir()}
    assert api.post(f"{V1}/drafts/{draft_id}/approve", json={}).status_code == 200
    d = _wait(api, draft_id, "review")
    assert "old format" in d["error"] and "migrate_library" in d["error"]
    assert {f: f.read_bytes() for f in target.parent.iterdir()} == before


def test_mig09_importing_the_script_does_nothing(tmp_path):
    """engines() imports every module in desktop/tts, so the server does too."""
    _book(tmp_path, "a-book-0123abcd", [_chapter("ch000.m4a")])
    before = _state(tmp_path)
    env = {**os.environ, "EPUB2EAR_DATA": str(tmp_path)}
    out = subprocess.run([sys.executable, "-c", "import desktop.tts.migrate_library"], cwd=PROJECT, env=env,
                         capture_output=True, text=True, check=True)
    assert out.stdout == "" and _state(tmp_path) == before
    # the command the server prints
    out = subprocess.run([sys.executable, "-m", "desktop.tts.migrate_library"], cwd=PROJECT, env=env,
                         capture_output=True, text=True, check=True)
    assert "Dry run" in out.stdout and _state(tmp_path) == before
