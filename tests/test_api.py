"""API v1 contract tests (D-032): one test per endpoint, the error format, and the frontend/backend split.
IDs refer to desktop/docs/test-cases.md (API-xx). The flow tests are in tests/test_server.py.
"""
import io
import json
import os
import re
import threading
import time
import zipfile
from pathlib import Path
from urllib.parse import unquote

import pytest

from desktop import PROJECT
from desktop.paths import DataPaths
from desktop.server import api as api_module
from desktop.server import drafts as drafts_module
from desktop.server import errors, library
from desktop.server.context import AppContext
from desktop.server.drafts import CANCELLED_MESSAGE
from desktop.server.library import zip_stream
from desktop.tts.manifest import write_manifest
from tests.helpers import (
    AUDIO,
    FOUR,
    STORY,
    V1,
    Client,
    CountingTTS,
    FakeTTS,
    approve_draft,
    rename_first_chapter,
    upload_draft,
    wait_draft,
    write_book,
)

STATIC = PROJECT / "desktop" / "web"

# The whole v1 surface. Changing the API means changing this list on purpose (the Android app depends on it).
EXPECTED_ROUTES = {
    ("GET", "/api/v1/info"),
    ("POST", "/api/v1/session"),
    ("GET", "/api/v1/qr"),
    ("GET", "/api/v1/voices/{voice}/sample"),
    ("GET", "/api/v1/voices/start"),
    ("GET", "/api/v1/voices/samples"),
    ("DELETE", "/api/v1/voices/samples"),
    ("GET", "/api/v1/engines/{engine}/assets"),
    ("POST", "/api/v1/engines/{engine}/assets/{asset}"),
    ("DELETE", "/api/v1/engines/{engine}/assets/{asset}"),
    ("GET", "/api/v1/settings/tts"),
    ("PUT", "/api/v1/settings/tts"),
    ("POST", "/api/v1/drafts"),
    ("POST", "/api/v1/drafts/cleaned"),
    ("GET", "/api/v1/drafts"),
    ("GET", "/api/v1/drafts/{draft_id}"),
    ("GET", "/api/v1/drafts/{draft_id}/chapters/{n}"),
    ("GET", "/api/v1/drafts/{draft_id}/std.epub"),
    ("PUT", "/api/v1/drafts/{draft_id}/std.epub"),
    ("POST", "/api/v1/drafts/{draft_id}/approve"),
    ("POST", "/api/v1/drafts/{draft_id}/cancel"),
    ("DELETE", "/api/v1/drafts/{draft_id}"),
    ("GET", "/api/v1/jobs"),
    ("GET", "/api/v1/jobs/{job_id}"),
    ("POST", "/api/v1/jobs/{job_id}/cancel"),
    ("GET", "/api/v1/books"),
    ("GET", "/api/v1/books/{book_id}"),
    ("GET", "/api/v1/books/{book_id}/files/{name}"),
    ("GET", "/api/v1/books/{book_id}/download"),
    ("DELETE", "/api/v1/books/{book_id}"),
}


@pytest.fixture
def book(api):
    """A finished book written straight into the library, without converting anything."""
    d = api.ctx.paths.library / "made-up-book-0123abcd"
    d.mkdir(parents=True)
    (d / "ch000.m4a").write_bytes(AUDIO)
    (d / "cover.jpg").write_bytes(b"\xff\xd8 made-up cover")
    (d / "book.json").write_text(json.dumps({
        "format": 2, "id": d.name, "title": "A Made-Up Book", "author": "Nobody", "language": "en",
        "cover": "cover.jpg", "voice": "af_heart", "speed": 1.0, "complete": True, "chapter_selection": None,
        "chapters_total": 1, "created": 1700000000, "duration_ms": 1500,
        "chapters": [{"index": 0, "number": 1, "title": "One", "audio": "ch000.m4a", "duration_ms": 1500,
                      "size_bytes": len(AUDIO), "updated_ms": 1700000000000, "voice": "af_heart", "speed": 1.0,
                      "text_sha1": None, "sentences": [
                          {"i": 0, "p": 0, "text": "Hello there.", "start_ms": 300, "end_ms": 1500}]}],
    }), encoding="utf-8")
    return d


# ---------------------------------------------------------------- contract

def test_api01_routes_are_exactly_v1(api):
    spec = api.get("/openapi.json").json()
    routes = {(m.upper(), p) for p, ops in spec["paths"].items() for m in ops}
    assert routes == EXPECTED_ROUTES
    assert spec["info"]["version"] == "1"
    for name in ("Draft", "DraftDetail", "Job", "BookSummary", "Book", "Info", "ApproveRequest", "Error"):
        assert name in spec["components"]["schemas"], name
    assert api.get("/docs").status_code == 200


def test_api02_old_unversioned_routes_are_gone(api):
    assert api.get("/api/books").status_code == 404
    assert api.get("/api/jobs").status_code == 404
    assert api.post("/api/clean", files={"file": ("x.txt", b"x")}).status_code == 404
    assert api.post("/api/convert", files={"file": ("x.txt", b"x")}).status_code == 404


def test_api03_page_calls_only_existing_v1_routes():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert re.search(r"const API = '/api/v1';", js)
    assert "/api/" not in js.replace("const API = '/api/v1';", "")  # no other hard-coded API path
    calls = re.findall(r"\$\{API\}(/[^`'\s]*)|getJSON\(['`](/[^'`]*)['`]", js)
    paths = {a or b for a, b in calls}
    assert len(paths) >= 10
    patterns = [re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", p.removeprefix(V1)) + "$")
                for _m, p in EXPECTED_ROUTES]
    for path in paths:
        concrete = re.sub(r"\$\{[^}]+\}", "x", path).split("?")[0]  # a query string is not part of the route
        assert any(p.match(concrete) for p in patterns), path
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert "<script>" not in html and "<style>" not in html  # markup only; code and style are separate files


def test_ui41_page_loads_the_library_without_jobs():
    """Text only: it must start with a value that librarySig never returns, or the Library tab can stay blank."""
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "let lastLibrarySig = null;" in js
    assert "{ await loadBooks(); lastLibrarySig = sig; }" in js  # saved after loading, so a failure is tried again


def test_api04_backend_has_no_http_in_it():
    for name in ("errors", "worker", "speech", "jobs", "drafts", "library", "samples", "assets"):
        src = (PROJECT / "desktop" / "server" / f"{name}.py").read_text(encoding="utf-8")
        assert "fastapi" not in src and "HTTPException" not in src, name
    assert issubclass(errors.NotFound, errors.ServiceError) and errors.NotFound.status == 404
    assert errors.Conflict.status == 409 and errors.Invalid.status == 400


def test_api05_test_data_folder_is_not_the_project():
    data = Path(os.environ["EPUB2EAR_DATA"]).resolve()
    assert data != PROJECT and DataPaths.from_env().drafts.parent == data  # conftest's folder


def test_api06_old_variable_names_still_read(monkeypatch):
    """D-053: EPUB2EAR_<name> first, else the name before the rename, EBOOK_AUDIO_<name>."""
    from desktop import env

    monkeypatch.delenv("EPUB2EAR_X", raising=False)
    monkeypatch.delenv("EBOOK_AUDIO_X", raising=False)
    assert env("X") == (None, "EPUB2EAR_X")
    monkeypatch.setenv("EBOOK_AUDIO_X", "old")
    assert env("X") == ("old", "EBOOK_AUDIO_X")
    monkeypatch.setenv("EPUB2EAR_X", "new")
    assert env("X") == ("new", "EPUB2EAR_X")


# ---------------------------------------------------------------- page and static files

def test_api28_page_and_static_files(api):
    r = api.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"] and "/static/app.js" in r.text
    assert "text/css" in api.get("/static/app.css").headers["content-type"]
    js = api.get("/static/app.js")
    assert js.status_code == 200 and "javascript" in js.headers["content-type"]
    assert api.get("/static/nope.js").status_code == 404


def test_api33_browsers_check_for_new_page_files(api):
    """An old app.js with a new index.html gave a button with no text (D-075)."""
    page = api.get("/")
    assert page.headers["cache-control"] == "no-cache"
    files = re.findall(r'(?:src|href)="(/static/[^"]+)"', page.text)
    assert len(files) == 2 and all("?v=" in f for f in files)  # past the copies kept from before the header
    for url in [*files, "/static/i18n/en.json"]:
        r = api.get(url)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache", url
        again = api.get(url, headers={"If-None-Match": r.headers["etag"]})
        assert again.status_code == 304 and again.headers["cache-control"] == "no-cache", url  # nothing sent again


# ---------------------------------------------------------------- server

def test_api07_info(api):
    info = api.get(f"{V1}/info").json()
    assert info["api_version"] == 1 and info["url"].startswith("http://") and info["url"].endswith(":8000")
    assert "af_heart" in info["voices"] and info["default_voice"] in info["voices"]
    assert info["ocr_modes"] == ["auto", "always", "never"]
    assert info["ocr_langs"] == ["en", "zh"]  # D-054


# ---------------------------------------------------------------- drafts

def test_api08_draft_list_and_detail(api):
    assert api.get(f"{V1}/drafts").json() == []
    draft_id = upload_draft(api, "story.txt", STORY.encode(), voice="bf_emma", speed=1.2)
    d = wait_draft(api, draft_id, "review")
    assert d["voice"] == "bf_emma" and d["speed"] == 1.2 and d["report"]["chapters"][0][0] == "Chapter 1"
    listed = api.get(f"{V1}/drafts").json()
    assert [x["id"] for x in listed] == [draft_id] and "report" not in listed[0]


def test_api09_approve_takes_json_with_defaults(api):
    draft_id = upload_draft(api, "story.txt", STORY.encode(), voice="bm_lewis", speed=1.3)
    wait_draft(api, draft_id, "review")
    assert api.post(f"{V1}/drafts/{draft_id}/approve", json={"speed": 3}).status_code == 400
    assert api.post(f"{V1}/drafts/{draft_id}/approve", json={"speed": "fast"}).status_code == 422
    r = api.post(f"{V1}/drafts/{draft_id}/approve")  # no body: the upload's voice and speed
    assert r.status_code == 200
    job = api.get(f"{V1}/jobs/{r.json()['job_id']}").json()
    assert job["voice"] == "bm_lewis" and job["speed"] == 1.3
    assert api.post(f"{V1}/drafts/nope/approve", json={}).status_code == 404


def test_api10_std_download_before_cleaning_is_conflict(api, monkeypatch):
    gate, real = threading.Event(), drafts_module.normalize
    monkeypatch.setattr(drafts_module, "normalize", lambda *a, **k: gate.wait(10) and real(*a, **k))
    try:
        draft_id = upload_draft(api, "story.txt", STORY.encode())  # held before its cleaning starts
        for path in (f"/drafts/{draft_id}/std.epub", f"/drafts/{draft_id}/chapters/0"):
            r = api.get(V1 + path)
            assert r.status_code == 409 and r.json()["detail"] == "This book is not cleaned yet", path
        assert api.get(f"{V1}/drafts/{draft_id}").json()["report"] is None
        r = api.put(f"{V1}/drafts/{draft_id}/std.epub", files={"file": ("x.epub", b"x")})
        assert r.status_code == 409
        assert api.delete(f"{V1}/drafts/{draft_id}").status_code == 409  # still cleaning
    finally:
        gate.set()
    wait_draft(api, draft_id, "review")


# ---------------------------------------------------------------- jobs

def test_api11_job_progress_until_done(api):
    draft_id = upload_draft(api, "story.txt", STORY.encode())
    wait_draft(api, draft_id, "review")
    job_id = api.post(f"{V1}/drafts/{draft_id}/approve", json={}).json()["job_id"]
    end, job = time.time() + 30, None
    while time.time() < end:
        job = api.get(f"{V1}/jobs/{job_id}").json()
        if job["status"] in ("done", "error"):
            break
        time.sleep(0.05)
    assert job["status"] == "done" and job["total"] > 0 and job["done"] == job["total"]
    assert job["draft_id"] == draft_id and job["book_id"] and "_path" not in job
    assert [j["id"] for j in api.get(f"{V1}/jobs").json()] == [job_id]
    r = api.get(f"{V1}/jobs/nope")
    assert r.status_code == 404 and r.json() == {"detail": "No such job", "code": "not_found"}


# ---------------------------------------------------------------- library

def test_api12_book_list_and_manifest(api, book):
    [summary] = api.get(f"{V1}/books").json()
    assert summary["id"] == book.name and summary["chapters"] == 1 and summary["complete"] is True
    assert summary["size_bytes"] > len(AUDIO) and summary["cover"] == "cover.jpg"
    m = api.get(f"{V1}/books/{book.name}").json()
    assert m["chapters"][0]["audio"] == "ch000.m4a" and m["chapters"][0]["sentences"][0]["start_ms"] == 300
    assert m["chapter_selection"] is None  # fields outside the schema still come through
    for bad in ("nope", "UPPER", "..%2Fdrafts"):
        r = api.get(f"{V1}/books/{bad}")
        assert r.status_code == 404 and "detail" in r.json(), bad


def _count_reads(monkeypatch) -> list[str]:
    """The folder names of the manifests the library reads from now on."""
    reads = []
    real = library.read_manifest
    monkeypatch.setattr(library, "read_manifest", lambda folder: reads.append(folder.name) or real(folder))
    return reads


def test_api34_unchanged_books_are_not_read_again(api, book, monkeypatch):
    write_book(api, "second-book", "Second", ["One", "Two"])
    reads = _count_reads(monkeypatch)
    first = api.get(f"{V1}/books").json()
    assert len(first) == 2 and sorted(reads) == [book.name, "second-book"]
    assert api.get(f"{V1}/books").json() == first and len(reads) == 2


def test_api34_what_is_not_in_the_manifest_stays_up_to_date(api, book, monkeypatch):
    busy = set()
    lib = library.Library(api.ctx.paths, lambda: busy)
    [before] = lib.books()
    reads = _count_reads(monkeypatch)
    busy.add(book.name)
    (book / "ch001.m4a").write_bytes(AUDIO)  # the next chapter, before book.json is written again
    assert lib.books() == [{**before, "converting": True, "size_bytes": before["size_bytes"] + len(AUDIO)}]
    busy.clear()
    (book / "ch001.m4a").unlink()
    assert lib.books() == [before] and reads == []


def test_api34_a_changed_book_shows_up(api, book, monkeypatch):
    write_book(api, "second-book", "Second", ["One"])
    assert len(api.get(f"{V1}/books").json()) == 2
    reads = _count_reads(monkeypatch)

    def titles():
        return {b["id"]: b["title"] for b in api.get(f"{V1}/books").json()}

    m = json.loads((book / "book.json").read_text(encoding="utf-8"))
    write_manifest(book, {**m, "title": "A Renamed Book"})
    assert titles() == {book.name: "A Renamed Book", "second-book": "Second"} and reads == [book.name]
    st = (book / "book.json").stat()  # another size with the same time, as a copy or a sync tool can leave it
    write_manifest(book, {**m, "title": "Short"})
    os.utime(book / "book.json", ns=(st.st_atime_ns, st.st_mtime_ns))
    assert titles()[book.name] == "Short"
    (book / "book.json").write_text("{damaged", encoding="utf-8")
    assert titles() == {"second-book": "Second"}
    write_manifest(book, m)  # repaired
    assert titles()[book.name] == "A Made-Up Book"
    assert api.delete(f"{V1}/books/{book.name}").status_code == 200
    assert titles() == {"second-book": "Second"}
    assert "second-book" not in reads


def test_api13_file_download_with_range(api, book):
    url = f"{V1}/books/{book.name}/files/ch000.m4a"
    full = api.get(url)
    assert full.status_code == 200 and full.content == AUDIO and full.headers["accept-ranges"] == "bytes"
    part = api.get(url, headers={"Range": "bytes=0-99"})
    assert part.status_code == 206 and part.content == AUDIO[:100]
    rest = api.get(url, headers={"Range": "bytes=2000-"})  # resuming a download
    assert rest.status_code == 206 and rest.content == AUDIO[2000:]
    assert api.get(f"{V1}/books/{book.name}/files/cover.jpg").content.startswith(b"\xff\xd8")
    for name in ("missing.m4a", ".hidden", "..%2Fbook.json", "..%5Cbook.json"):
        assert api.get(f"{V1}/books/{book.name}/files/{name}").status_code == 404, name


def _attachment_name(r) -> str:
    """The saved file name a browser takes from Content-Disposition (filename* wins over filename)."""
    cd = r.headers["content-disposition"]
    assert cd.startswith("attachment;"), cd
    m = re.search(r"filename\*=utf-8''([^;]+)", cd)
    return unquote(m.group(1)) if m else re.search(r'filename="([^"]*)"', cd).group(1)


def test_api18_chapter_download_name(api, book):
    url = f"{V1}/books/{book.name}/files/ch000.m4a"
    inline = api.get(url)  # the player's request: no attachment, so playback stays inline
    assert inline.status_code == 200 and "content-disposition" not in inline.headers
    r = api.get(url, params={"download": 1})
    assert r.status_code == 200 and r.content == AUDIO
    assert _attachment_name(r) == "A Made-Up Book - Ch 01 - One.m4a"
    part = api.get(url, params={"download": 1}, headers={"Range": "bytes=2000-"})  # a resumed download
    assert part.status_code == 206 and part.content == AUDIO[2000:]
    assert _attachment_name(part) == "A Made-Up Book - Ch 01 - One.m4a"
    cover = api.get(f"{V1}/books/{book.name}/files/cover.jpg", params={"download": 1})
    assert _attachment_name(cover) == "A Made-Up Book - cover.jpg"
    assert "content-disposition" not in api.get(f"{V1}/books/{book.name}/files/cover.jpg").headers
    assert api.get(f"{V1}/books/{book.name}/files/missing.m4a", params={"download": 1}).status_code == 404
    assert api.get(f"{V1}/books/nope/files/ch000.m4a", params={"download": 1}).status_code == 404
    js = (STATIC / "app.js").read_text(encoding="utf-8")  # the reader's per-chapter button uses it
    assert re.search(r"files/\$\{esc\(c\.audio\)\}\?download=1\" download", js)
    assert "a.dl').forEach(a => a.onclick = e => e.stopPropagation())" in js  # downloading doesn't switch chapter


def test_api19_download_names_are_safe_and_keep_unicode(api):
    d = write_book(api, "odd-names-0123abcd", 'What/Why: "A" <Tale>?. ', ["中文 章节", "", "Line\nbreak|pipe..."])
    names = [_attachment_name(api.get(f"{V1}/books/{d.name}/files/ch{i:03d}.m4a", params={"download": 1}))
             for i in range(3)]
    assert names == ["What Why A Tale - Ch 01 - 中文 章节.m4a",
                     "What Why A Tale - Ch 02.m4a",
                     "What Why A Tale - Ch 03 - Line break pipe.m4a"]
    long = write_book(api, "long-book-0123abcd", "T" * 300, [f"c{i}" for i in range(120)])
    name = api.ctx.library.download_name(long.name, "ch007.m4a")
    assert name.endswith(".m4a") and len(name.encode()) <= 200 and " - " not in name  # cut inside the long title
    cjk = write_book(api, "cjk-book-0123abcd", "长" * 60, ["章" * 40])  # 300 bytes of UTF-8 before the cut
    name = api.ctx.library.download_name(cjk.name, "ch000.m4a")
    assert name.endswith(".m4a") and len(name.encode()) <= 200 and not name.endswith("-.m4a")
    assert name.startswith("长" * 60 + " - Ch 01 - 章")  # cut between whole characters, never inside one
    assert api.ctx.library.download_name(long.name, "ch119.m4a").startswith("T")
    short = write_book(api, "short-book-0123abcd", "Short", [f"c{i}" for i in range(120)])
    assert api.ctx.library.download_name(short.name, "ch007.m4a") == "Short - Ch 008 - c7.m4a"  # 3 digits for 100+ chapters
    untitled = write_book(api, "untitled-0123abcd", "", ["One"])
    assert api.ctx.library.download_name(untitled.name, "ch000.m4a") == "Ch 01 - One.m4a"


def test_api18_download_name_uses_chapter_number(api):
    d = write_book(api, "only-four-0123abcd", "Partial", ["One", "Two", "Three", "Four"])
    m = json.loads((d / "book.json").read_text(encoding="utf-8"))
    m["chapters"] = [{**m["chapters"][3], "number": 4}]
    m["chapters_total"] = 120
    (d / "book.json").write_text(json.dumps(m), encoding="utf-8")
    assert api.ctx.library.download_name(d.name, "ch003.m4a") == "Partial - Ch 004 - Four.m4a"  # padded for 120 chapters
    assert api.get(f"{V1}/books/{d.name}").json()["chapters"][0]["number"] == 4


def _zip(api, book_id):
    """The whole book's download: the zip's name, and its files by name."""
    r = api.get(f"{V1}/books/{book_id}/download")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip", r.text
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert z.testzip() is None
        assert all(i.compress_type == zipfile.ZIP_STORED for i in z.infolist())
        assert len(set(z.namelist())) == len(z.namelist())
        return _attachment_name(r), {n: z.read(n) for n in z.namelist()}


def test_api29_download_a_whole_book(api, book):
    (book / "ch001.tmp.m4a").write_bytes(b"half-written")
    big = os.urandom(700_000)  # more than one chunk
    (book / "ch000.m4a").write_bytes(big)
    assert _zip(api, book.name) == ("A Made-Up Book.zip", {
        "A Made-Up Book - Ch 01 - One.m4a": big,
        "A Made-Up Book - cover.jpg": b"\xff\xd8 made-up cover"})
    (book / "cover.jpg").unlink()
    assert list(_zip(api, book.name)[1]) == ["A Made-Up Book - Ch 01 - One.m4a"]


def test_api30_whole_book_names(api):
    d = write_book(api, "zh-0123abcd", "蛤蟆/故事", ["第一章", "第二章", "第三章"])
    m = json.loads((d / "book.json").read_text(encoding="utf-8"))
    m["chapters"] = m["chapters"][1:]  # chapter 1 isn't converted
    (d / "book.json").write_text(json.dumps(m), encoding="utf-8")
    name, files = _zip(api, d.name)
    assert name == "蛤蟆 故事.zip" and list(files) == ["蛤蟆 故事 - Ch 02 - 第二章.m4a", "蛤蟆 故事 - Ch 03 - 第三章.m4a"]
    long = write_book(api, "long-0123abcd", "T" * 300, ["One", "Two"])  # the readable names are cut to the same text
    name, files = _zip(api, long.name)
    assert len(name) == 200 and list(files) == ["ch000.m4a", "ch001.m4a"]
    assert _zip(api, write_book(api, "untitled-0123abcd", "", ["One"]).name)[0] == "untitled-0123abcd.zip"


def test_api31_whole_book_refusals(api, book):
    def refused(book_id, status, text):
        r = api.get(f"{V1}/books/{book_id}/download")
        assert r.status_code == status and text in r.json()["detail"], r.text

    refused("nope", 404, "No such book")
    gap = write_book(api, "gap-0123abcd", "Gap", ["One", "Two"])
    (gap / "ch001.m4a").unlink()
    refused(gap.name, 409, "chapter 2 is missing")
    refused(write_book(api, "empty-0123abcd", "Empty", []).name, 409, "no converted chapters")
    m = json.loads((book / "book.json").read_text(encoding="utf-8"))
    (book / "book.json").write_text(json.dumps({**m, "format": 1}), encoding="utf-8")
    refused(book.name, 409, "old format")


def test_api32_a_stopped_zip_lets_go_of_the_files(api, book):
    """Windows can't delete a file that is still open."""
    stream = zip_stream(api.ctx.library.download_files(book.name)[1])
    assert next(stream)
    stream.close()
    assert api.delete(f"{V1}/books/{book.name}").status_code == 200 and not book.exists()


# ---------------------------------------------------------------- choosing chapters (D-035)

def test_api20_convert_chosen_chapters_into_one_book(api):
    draft_id = upload_draft(api, "story.txt", STORY.encode())
    d = wait_draft(api, draft_id, "review")
    assert d["converted"] == [] and d["book_voice"] is None
    for bad in ([], [0], [99], [1, 1]):
        r = api.post(f"{V1}/drafts/{draft_id}/approve", json={"chapters": bad})
        assert r.status_code == 400 and isinstance(r.json()["detail"], str), bad
    assert api.post(f"{V1}/drafts/{draft_id}/approve", json={"chapters": ["x"]}).status_code == 422

    d = approve_draft(api, draft_id, chapters=[2], voice="bf_emma")
    assert d["status"] == "done" and d["converted"] == [2] and d["last_chapters"] == [2]
    assert d["book_voice"] == "bf_emma" and d["book_speed"] == 1.0
    [b] = api.get(f"{V1}/books").json()
    assert b["id"] == d["book_id"] and (b["chapters"], b["chapters_total"], b["complete"]) == (1, 2, False)
    assert b["converting"] is False

    d = approve_draft(api, draft_id, chapters=[1], voice="af_heart")  # without it, the draft's last voice (bf_emma)
    assert d["converted"] == [1, 2]
    [b] = api.get(f"{V1}/books").json()  # still one book
    assert (b["chapters"], b["complete"]) == (2, True)
    m = api.get(f"{V1}/books/{b['id']}").json()
    assert [(c["number"], c["voice"]) for c in m["chapters"]] == [(1, "af_heart"), (2, "bf_emma")]
    approve_draft(api, draft_id, chapters=[1, 2])  # all of them: null
    # each job says what it converted, so a phone can download just that (android A-036). In any order: jobs made
    # within one tick of the clock aren't sorted by time
    converted = [j["chapters"] for j in api.get(f"{V1}/jobs").json()]
    assert len(converted) == 3 and all(chapters in converted for chapters in (None, [1], [2]))


def test_api21_edited_chapter_counts_as_not_converted(api):
    draft_id = upload_draft(api, "story.txt", STORY.encode())
    wait_draft(api, draft_id, "review")
    assert approve_draft(api, draft_id)["converted"] == [1, 2]
    edited = rename_first_chapter(api.get(f"{V1}/drafts/{draft_id}/std.epub").content, "The Dark Night")
    assert api.put(f"{V1}/drafts/{draft_id}/std.epub", files={"file": ("x.std.epub", edited)}).status_code == 200
    d = api.get(f"{V1}/drafts/{draft_id}").json()
    assert d["converted"] == [2] and d["last_chapters"] is None


def test_api22_library_says_converting_while_queued_or_running(api):
    gate = threading.Event()

    class SlowTTS(type(api.ctx.speech.tts)):
        def synth(self, text, voice=None, speed=None):
            gate.wait(10)
            return super().synth(text, voice, speed)

    draft_id = upload_draft(api, "story.txt", STORY.encode())
    wait_draft(api, draft_id, "review")
    approve_draft(api, draft_id, chapters=[1])  # the book exists, with chapter 1
    assert api.get(f"{V1}/books").json()[0]["converting"] is False
    api.ctx.speech.tts = SlowTTS(api.ctx.paths)
    try:
        assert api.post(f"{V1}/drafts/{draft_id}/approve", json={"chapters": [2]}).status_code == 200
        [b] = api.get(f"{V1}/books").json()  # held at the first sentence: queued or running
        assert b["converting"] is True and b["chapters"] == 1
    finally:
        gate.set()
    wait_draft(api, draft_id, "done")
    [b] = api.get(f"{V1}/books").json()
    assert b["converting"] is False and b["complete"] is True


# ---------------------------------------------------------------- Ctrl+C at any point

def test_api23_interrupted_chapter_write_is_cleaned_and_resumes(api, tmp_path, monkeypatch):
    from desktop.tts import build
    src = tmp_path / "four.txt"
    src.write_text(FOUR, encoding="utf-8")
    real_run, calls = build.subprocess.run, []

    def ffmpeg_then_ctrl_c(cmd, **kw):  # chapter 1 encodes; Ctrl+C while ffmpeg writes chapter 2
        calls.append(cmd)
        if len(calls) == 2:
            Path(cmd[-1]).write_bytes(b"half an m4a")
            raise KeyboardInterrupt
        return real_run(cmd, **kw)

    monkeypatch.setattr(build.subprocess, "run", ffmpeg_then_ctrl_c)
    with pytest.raises(KeyboardInterrupt):
        build.build_book(src, backend=FakeTTS(), merge=True, paths=api.ctx.paths)
    monkeypatch.setattr(build.subprocess, "run", real_run)
    [d] = [p for p in api.ctx.paths.library.iterdir()]
    assert sorted(f.name for f in d.iterdir()) == ["book.json", "ch000.m4a", "ch001.tmp.m4a"]
    assert [c["audio"] for c in json.loads((d / "book.json").read_text(encoding="utf-8"))["chapters"]] == ["ch000.m4a"]
    [summary] = api.get(f"{V1}/books").json()  # still listed and playable, the half file not counted
    assert summary["size_bytes"] == (d / "book.json").stat().st_size + (d / "ch000.m4a").stat().st_size
    assert api.get(f"{V1}/books/{d.name}/files/ch001.m4a").status_code == 404

    api.ctx.paths.samples.mkdir(parents=True)
    sample_tmp = api.ctx.paths.samples / "af_heart-1234abcd.tmp.m4a"
    sample_tmp.write_bytes(b"half")
    assert sorted(f.name for f in api.ctx.library.clean_leftovers()) == ["af_heart-1234abcd.tmp.m4a", "ch001.tmp.m4a"]
    assert not (d / "ch001.tmp.m4a").exists() and (d / "ch000.m4a").exists()

    resumed = CountingTTS()  # chapter 2 was fully synthesized before ffmpeg was cut off: all from the cache
    build.build_book(src, backend=resumed, merge=True, paths=api.ctx.paths)
    assert "Chapter 2" not in resumed.calls and "Chapter 3" in resumed.calls
    m = json.loads((d / "book.json").read_text(encoding="utf-8"))
    assert [c["number"] for c in m["chapters"]] == [1, 2, 3, 4] and m["complete"] is True


def test_api24_server_start_cleans_and_exits_promptly(monkeypatch, capsys, tmp_path):
    from desktop.server import app as server_app
    from desktop.server import network
    from desktop.server.library import Library
    seen = {}
    monkeypatch.setenv("EPUB2EAR_DATA", str(tmp_path))
    monkeypatch.setattr(server_app, "advertise", lambda port, addresses: seen.update(mdns=addresses))  # -> None
    monkeypatch.setattr(network, "phone_addresses", lambda override=None: [
        {"address": "192.168.24.154", "adapter": "Wi-Fi"}, {"address": "10.251.93.75", "adapter": "ZeroTier"}])
    monkeypatch.setattr(Library, "clean_leftovers", lambda self: seen.setdefault("cleaned", True) and [])
    monkeypatch.setattr("uvicorn.run", lambda app, **kw: seen.update(kw))
    monkeypatch.setattr("sys.argv", ["ebook-server", "--port", "8799"])
    server_app.main()
    assert seen["cleaned"] and seen["port"] == 8799
    # the first Ctrl+C waits at most this long for open downloads before closing them
    assert seen["timeout_graceful_shutdown"] == server_app.SHUTDOWN_GRACE_S <= 2
    # the banner sends the phone to the QR code (which holds the token) and lists no addresses; mDNS still gets them
    out = capsys.readouterr().out
    assert "Phone:        scan the QR code at http://localhost:8799" in out
    assert "192.168.24.154" not in out and "10.251.93.75" not in out
    assert seen["mdns"] == ["192.168.24.154", "10.251.93.75"]


# ---------------------------------------------------------------- cancel, delete while converting (D-038)

def _held_tts(api):
    """A TTS that waits at every sentence until the gate opens; `started` is set at the first one."""
    gate, started = threading.Event(), threading.Event()

    class HeldTTS(type(api.ctx.speech.tts)):
        def synth(self, text, voice=None, speed=None):
            started.set()
            gate.wait(10)
            return super().synth(text, voice, speed)

    return HeldTTS(api.ctx.paths), gate, started


def test_api25_cancel_running_and_queued_conversions(api):
    tts, gate, started = _held_tts(api)
    api.ctx.speech.tts = tts
    first = upload_draft(api, "story.txt", STORY.encode())
    second = upload_draft(api, "other.txt", STORY.replace("dark night", "bright day").encode())
    wait_draft(api, first, "review"), wait_draft(api, second, "review")
    running = api.post(f"{V1}/drafts/{first}/approve", json={}).json()["job_id"]
    assert started.wait(10)  # held at its first sentence
    queued = api.post(f"{V1}/drafts/{second}/approve", json={}).json()["job_id"]
    try:
        r = api.post(f"{V1}/jobs/{queued}/cancel")
        assert r.status_code == 200 and r.json()["status"] == "cancelled"
        d = api.get(f"{V1}/drafts/{second}").json()
        assert d["status"] == "review" and d["message"] == CANCELLED_MESSAGE
        r = api.post(f"{V1}/drafts/{first}/cancel")  # the draft's own button
        assert r.status_code == 200 and r.json()["id"] == running and r.json()["message"] == "Cancelling…"
    finally:
        gate.set()
    d = wait_draft(api, first, "review")
    assert d["message"] == CANCELLED_MESSAGE and d["error"] is None
    assert api.get(f"{V1}/jobs/{running}").json()["status"] == "cancelled"
    assert api.get(f"{V1}/jobs/{queued}").json()["done"] == 0  # never started
    for path in (f"/jobs/{running}/cancel", f"/jobs/{queued}/cancel", f"/drafts/{first}/cancel"):
        r = api.post(V1 + path)
        assert r.status_code == 409 and isinstance(r.json()["detail"], str), path
    assert api.post(f"{V1}/jobs/nope/cancel").status_code == 404
    made_before = {text for _voice, text in tts.calls}
    assert made_before  # the sentence that was being made when the cancel came is cached

    resumed = type(tts).__mro__[1](api.ctx.paths)  # a plain RecordingTTS: the server keeps working, approving again resumes
    api.ctx.speech.tts = resumed
    d = approve_draft(api, first)
    assert d["status"] == "done" and d["converted"] == [1, 2]
    assert not made_before & {text for _voice, text in resumed.calls}
    assert api.get(f"{V1}/books").status_code == 200


def test_api26_no_delete_while_converting(api):
    draft_id = upload_draft(api, "story.txt", STORY.encode())
    wait_draft(api, draft_id, "review")
    book_id = approve_draft(api, draft_id, chapters=[1])["book_id"]
    tts, gate, started = _held_tts(api)
    api.ctx.speech.tts = tts
    api.post(f"{V1}/drafts/{draft_id}/approve", json={"chapters": [2]})
    try:
        r = api.delete(f"{V1}/books/{book_id}")
        assert r.status_code == 409 and "cancel" in r.json()["detail"]
        assert (api.ctx.paths.library / book_id / "book.json").exists()
        api.post(f"{V1}/drafts/{draft_id}/cancel")
    finally:
        gate.set()
    wait_draft(api, draft_id, "review")
    assert api.delete(f"{V1}/books/{book_id}").json() == {"ok": True}


def test_api27_draft_list_says_how_many_chapters_are_converted(api):
    draft_id = upload_draft(api, "story.txt", STORY.encode())
    wait_draft(api, draft_id, "review")
    assert api.get(f"{V1}/drafts").json()[0]["converted"] == []
    approve_draft(api, draft_id, chapters=[2])
    [d] = api.get(f"{V1}/drafts").json()
    assert d["converted"] == [2] and d["chapters"] == 2
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "t('draft.partial', { n: d.converted.length, total: d.chapters })" in js
    en = json.loads((STATIC / "i18n" / "en.json").read_text(encoding="utf-8"))
    assert en["draft.partial"] == "converted {n} of {total}"


def test_api14_delete_book(api, book):
    assert api.delete(f"{V1}/books/{book.name}").json() == {"ok": True}
    assert not book.exists() and api.get(f"{V1}/books").json() == []
    assert api.delete(f"{V1}/books/{book.name}").status_code == 404


def test_api15_errors_are_json_detail(api):
    for method, path in (("get", "/drafts/nope"), ("get", "/books/nope"), ("get", "/jobs/nope"),
                         ("get", "/voices/nope/sample"), ("delete", "/books/nope")):
        r = getattr(api, method)(V1 + path)
        assert r.status_code == 404 and r.headers["content-type"] == "application/json"
        assert isinstance(r.json()["detail"], str) and r.json()["code"] == "not_found", path
    r = api.post(f"{V1}/drafts")  # no file: FastAPI's own validation error, same "detail" key and no code
    assert r.status_code == 422 and isinstance(r.json()["detail"], list) and "code" not in r.json()


def test_api17_older_files_never_fail_a_list(tmp_path):
    """A draft.json from before D-030 (no ocr, few fields), and manifests that an old book, a null author or damage
    makes unusual. The server refuses to start with an old book (CTX-08): this one is copied in while it runs."""
    ctx = AppContext(DataPaths(tmp_path))
    old = ctx.paths.drafts / "abc123"
    old.mkdir(parents=True)
    (old / "draft.json").write_text(json.dumps(
        {"id": "abc123", "status": "error", "created": 1, "error": "x", "message": "Failed"}), encoding="utf-8")
    old_book = {"id": "old-book-0123abcd", "title": "Old", "chapters": [{"title": "One", "audio": "ch000.m4a"}]}
    for name, text in (("plain-0123abcd", json.dumps({"format": 2, "id": "plain-0123abcd", "title": "Plain",
                                                      "author": None, "chapters": []})),
                       ("old-book-0123abcd", json.dumps(old_book)),
                       ("damaged-0123abcd", '{"id": "dam'), ("a-list-0123abcd", "[]")):
        d = ctx.paths.library / name
        d.mkdir(parents=True)
        (d / "book.json").write_text(text, encoding="utf-8")
    (ctx.paths.library / "old-book-0123abcd" / "ch000.m4a").write_bytes(AUDIO)
    with Client(ctx) as client:  # the drafts are loaded when the server starts
        assert [(x["ocr"], x["ocr_lang"]) for x in client.get(f"{V1}/drafts").json()] == [("auto", "en")]
        assert client.get(f"{V1}/drafts/abc123").json()["report"] is None
        assert [(b["id"], b["author"]) for b in client.get(f"{V1}/books").json()] == [("plain-0123abcd", None)]
        assert client.get(f"{V1}/books/plain-0123abcd").json()["complete"] is False
        url = f"{V1}/books/old-book-0123abcd"
        for r in (client.get(url), client.get(f"{url}/files/ch000.m4a", params={"download": 1})):
            assert r.status_code == 409 and r.json()["code"] == "conflict"
            assert "old format" in r.json()["detail"] and "migrate_library" in r.json()["detail"]
    assert ctx.close()


def test_api16_service_raises_without_http(tmp_path):
    ctx = AppContext(DataPaths(tmp_path))
    with pytest.raises(errors.NotFound):
        ctx.drafts.get("nope")
    with pytest.raises(errors.Invalid, match="Upload an"):
        ctx.drafts.create(None, "x.docx")
    with pytest.raises(errors.NotFound):
        ctx.library.read("nope")
    with pytest.raises(errors.NotFound):
        ctx.samples.get("zz_nobody")
    assert api_module.PREFIX == "/api/v1"
