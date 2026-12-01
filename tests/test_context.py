"""The server's context (D-056): nothing at import, its own state, and the start order.
IDs: CTX-xx in desktop/docs/test-cases.md."""
import asyncio
import json
import os
import socket
import subprocess
import sys
import threading

import pytest
from fastapi import FastAPI

from desktop import PROJECT
from desktop.paths import DataPaths
from desktop.server import app as server_app
from desktop.server import network
from desktop.server.context import AppContext
from desktop.server.worker import Worker
from desktop.tts.manifest import MIGRATE_COMMAND
from desktop.tts.migrate_library import migrate
from tests.helpers import STORY, V1, Client, upload_draft, wait_draft


def _files(root):
    return {f.relative_to(root).as_posix(): f.read_bytes() for f in root.rglob("*") if f.is_file()}


def _interrupted_data(root):
    """A data folder as a Ctrl+C leaves it: a half-written chapter, and a draft that was converting."""
    half = root / "library" / "a-book-0123abcd" / "ch000.tmp.m4a"
    half.parent.mkdir(parents=True)
    half.write_bytes(b"half")
    draft = root / "drafts" / "abc123" / "draft.json"
    draft.parent.mkdir(parents=True)
    draft.write_text(json.dumps({"id": "abc123", "status": "converting", "created": 1}), encoding="utf-8")
    return half, draft


def test_ctx01_importing_the_server_does_nothing(tmp_path):
    """No thread, no file read or written, and EPUB2EAR_DATA isn't looked at: it is set only after the import here."""
    _interrupted_data(tmp_path / "before")
    before = _files(tmp_path / "before")
    code = ("import os, threading; import desktop.server.app as a; n = threading.active_count(); "
            f"os.environ['EPUB2EAR_DATA'] = {str(tmp_path / 'after')!r}; "
            "print(n, a.DataPaths.from_env().root.name, hasattr(a, 'app'))")
    env = {**os.environ, "EPUB2EAR_DATA": str(tmp_path / "before")}
    out = subprocess.run([sys.executable, "-c", code], cwd=PROJECT, env=env, capture_output=True, text=True, check=True)
    assert out.stdout.split() == ["1", "after", "False"]
    assert _files(tmp_path / "before") == before and not (tmp_path / "after").exists()


def test_ctx02_making_a_context_starts_nothing_and_shares_nothing(tmp_path):
    threads = threading.active_count()
    one, two = AppContext(DataPaths(tmp_path / "one")), AppContext(DataPaths(tmp_path / "two"))
    assert threading.active_count() == threads and list(tmp_path.iterdir()) == []
    one.jobs.jobs["x"] = {"status": "running", "voice": "af_heart", "book_id": "b"}
    one.drafts.drafts["y"] = {"id": "y", "status": "cleaning", "ocr_lang": "zh"}
    assert one.jobs.busy() and one.jobs.busy_books() == {"b"} and one.drafts.busy_scans() == {"zh"}
    assert not two.jobs.busy() and two.jobs.busy_books() == set() and two.drafts.busy_scans() == set()
    assert one.tokens.token() != two.tokens.token()
    assert one.speech.backend() is not two.speech.backend()


def _run_main(monkeypatch, tmp_path, *args, run=lambda app, **kw: None):
    monkeypatch.setenv("EPUB2EAR_DATA", str(tmp_path))
    monkeypatch.setattr(server_app, "advertise", lambda port, addresses: None)
    monkeypatch.setattr(network, "phone_addresses", lambda override=None: [
        {"address": override or "192.0.2.10", "adapter": ""}])
    monkeypatch.setattr("uvicorn.run", run)
    monkeypatch.setattr("sys.argv", ["epub2ear-server", *args])
    server_app.main()


def test_ctx03_leftovers_and_token_come_before_the_workers(monkeypatch, tmp_path):
    half, draft = _interrupted_data(tmp_path)
    threads, seen = threading.active_count(), {}

    def run(app, **kw):
        ctx = app.state.ctx
        seen.update(half=half.exists(), token=ctx.tokens.path.exists(), threads=threading.active_count(),
                    loaded=dict(ctx.drafts.drafts), draft=json.loads(draft.read_text(encoding="utf-8"))["status"],
                    advertise=ctx.advertise, port=ctx.port)
        with Client(ctx) as client:  # only now does the app start
            assert client.get(f"{V1}/drafts").json()[0]["status"] == "review"
        assert ctx.close()

    _run_main(monkeypatch, tmp_path, "--advertise", "my-pc.example", "--port", "8799", run=run)
    assert seen == {"half": False, "token": True, "threads": threads, "loaded": {}, "draft": "converting",
                    "advertise": "my-pc.example", "port": 8799}


def test_ctx10_open_only_with_the_option(monkeypatch, tmp_path):
    started = []
    monkeypatch.setattr(server_app, "run_and_open", lambda app, url, **kw: started.append((url, kw)))
    monkeypatch.setattr("webbrowser.open", lambda url: pytest.fail("opened"))
    _run_main(monkeypatch, tmp_path, "--port", "8798", run=lambda app, **kw: started.append((None, kw)))
    _run_main(monkeypatch, tmp_path, "--port", "8798", "--open", run=lambda app, **kw: pytest.fail("uvicorn.run"))
    settings = {"host": "0.0.0.0", "port": 8798, "log_level": "warning",
                "timeout_graceful_shutdown": server_app.SHUTDOWN_GRACE_S}
    assert started == [(None, settings), ("http://localhost:8798", settings)]  # the same settings both ways


def test_ctx13_this_pc_only(monkeypatch, tmp_path, capsys):
    """--host 127.0.0.1 (D-066): no mDNS and no QR codes, in /info either."""
    seen = []

    def run(app, **kw):
        info = Client(app.state.ctx).get(f"{V1}/info").json()
        seen.append((kw["host"], info["urls"], info["qr_svg"], info["url"]))

    _run_main(monkeypatch, tmp_path, "--port", "8798", run=run)
    assert seen[0][0] == "0.0.0.0" and seen[0][3] == "http://192.0.2.10:8798" and len(seen[0][1]) == 1
    assert "scan the QR code" in capsys.readouterr().out

    def run_main_alone(*args):  # like _run_main, but advertising fails
        monkeypatch.setattr(server_app, "advertise", lambda port, addresses: pytest.fail("advertised"))
        monkeypatch.setattr(network, "phone_addresses", lambda override=None: pytest.fail("looked for addresses"))
        monkeypatch.setattr("sys.argv", ["epub2ear-server", "--port", "8798", "--host", "127.0.0.1", *args])
        server_app.main()

    monkeypatch.setenv(network.ADVERTISE_ENV, "my-pc.example")  # ignored
    run_main_alone()
    assert seen[1] == ("127.0.0.1", [], None, "http://localhost:8798")
    assert "can't connect (--host 127.0.0.1)" in capsys.readouterr().out
    opened = []
    monkeypatch.setattr(server_app, "run_and_open", lambda app, url, **kw: opened.append((url, kw["host"])))
    run_main_alone("--open")
    assert opened == [("http://localhost:8798", "127.0.0.1")]


def test_ctx14_the_upload_limit_option(monkeypatch, tmp_path):
    seen = []
    for args in ([], ["--max-upload-mb", "5"]):
        _run_main(monkeypatch, tmp_path, *args, run=lambda app, **kw: seen.append(app.state.ctx.max_upload_mb))
    assert seen == [1024, 5]


@pytest.mark.parametrize("result", [True, False, OSError("no browser")])
def test_ctx11_the_page_opens_once_the_server_listens(monkeypatch, capsys, result):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    calls, done = [], threading.Event()

    def fake_open(url):
        with socket.create_connection(("127.0.0.1", port), timeout=5):  # fails if nothing listens yet
            calls.append((url, threading.current_thread() is threading.main_thread()))
        if isinstance(result, Exception):
            raise result
        return result

    def open_page(url, real=server_app.open_page):
        try:
            real(url)
        finally:
            done.set()

    async def main_loop(self):  # instead of serving until Ctrl+C
        for _ in range(1000):
            if done.is_set():
                return
            await asyncio.sleep(0.01)

    monkeypatch.setattr("webbrowser.open", fake_open)
    monkeypatch.setattr(server_app, "open_page", open_page)
    monkeypatch.setattr("uvicorn.Server.main_loop", main_loop)
    server_app.run_and_open(FastAPI(), f"http://localhost:{port}", host="127.0.0.1", port=port, log_level="warning")
    assert calls == [(f"http://localhost:{port}", False)]  # once, and not in the server's thread
    assert ("Couldn't open the browser" in capsys.readouterr().out) == (result is not True)


def test_ctx12_nothing_opens_when_the_port_is_taken(monkeypatch):
    monkeypatch.setattr(server_app, "open_page", lambda url: pytest.fail("opened"))
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        with pytest.raises(SystemExit) as stopped:
            server_app.run_and_open(FastAPI(), "http://localhost", host="127.0.0.1", port=port, log_level="critical")
    assert stopped.value.code not in (0, None)


@pytest.mark.parametrize("args", [["--tts", "nope"], ["--advertise", "http://x"], ["--advertise", "my-pc:9000"],
                                  ["--host", "192.168.1.5"], ["--host", "127.0.0.1", "--advertise", "my-pc"],
                                  ["--max-upload-mb", "0"], ["--max-upload-mb", "big"]])
def test_ctx04_bad_arguments_change_nothing(monkeypatch, tmp_path, args):
    _interrupted_data(tmp_path)
    (tmp_path / "server-token").write_text("old-token", encoding="utf-8")
    before = _files(tmp_path)
    with pytest.raises(SystemExit):
        _run_main(monkeypatch, tmp_path, "--new-token", *args, run=lambda app, **kw: pytest.fail("started"))
    assert _files(tmp_path) == before


def test_ctx08_an_old_library_stops_the_start_and_changes_nothing(monkeypatch, tmp_path, capsys):
    """Before leftovers, the token and the drafts (D-059). A damaged book.json doesn't stop it."""
    half, _ = _interrupted_data(tmp_path)
    (tmp_path / "server-token").write_text("old-token", encoding="utf-8")
    damaged = half.parent / "book.json"
    damaged.write_text('{"id": "a-bo', encoding="utf-8")
    old = tmp_path / "library" / "old-book-0123abcd"
    old.mkdir()
    (old / "book.json").write_text('{"id": "old-book-0123abcd", "title": "Old", "chapters": []}', encoding="utf-8")
    before = _files(tmp_path)
    with pytest.raises(SystemExit) as stopped:
        _run_main(monkeypatch, tmp_path, "--new-token", run=lambda app, **kw: pytest.fail("started"))
    assert stopped.value.code == 1 and _files(tmp_path) == before
    err = capsys.readouterr().err
    assert "old-book-0123abcd" in err and "a-book-0123abcd" not in err
    assert f"{MIGRATE_COMMAND} --apply" in err and MIGRATE_COMMAND.endswith("-m desktop.tts.migrate_library")

    assert migrate(DataPaths(tmp_path), apply=True) is False  # the damaged book is reported, the old one upgraded
    started = []
    _run_main(monkeypatch, tmp_path, run=lambda app, **kw: started.append(app))
    assert started and damaged.read_text(encoding="utf-8") == '{"id": "a-bo'


def test_ctx09_a_new_data_folder_starts(monkeypatch, tmp_path, capsys):
    """Neither the server's check nor the upgrade needs a library/ folder."""
    data, started = tmp_path / "new", []
    assert migrate(DataPaths(data), apply=False) and not data.exists()
    assert "Nothing to upgrade" in capsys.readouterr().out
    _run_main(monkeypatch, data, run=lambda app, **kw: started.append(app))
    assert started and (data / "library").is_dir()


def test_ctx05_the_draft_is_queued_before_the_worker_gets_its_job(api, monkeypatch):
    """A fast worker's "converting" must not be overwritten by approve()'s "queued"."""
    ctx, seen = api.ctx, []
    real = ctx.jobs.submit

    def submit(job):
        draft = ctx.drafts.get(job["draft_id"])
        seen.append((draft["status"], draft["job_id"] == job["id"]))
        real(job)

    monkeypatch.setattr(ctx.jobs, "submit", submit)
    draft_id = upload_draft(api, "story.txt", STORY.encode())
    wait_draft(api, draft_id, "review")
    assert api.post(f"{V1}/drafts/{draft_id}/approve", json={}).status_code == 200
    assert seen == [("queued", True)]
    wait_draft(api, draft_id, "done")


def test_ctx06_jobs_call_their_listeners_without_the_lock(tmp_path):
    ctx, seen = AppContext(DataPaths(tmp_path)), []
    ctx.jobs.subscribe(lambda job: seen.append((job["status"], ctx.jobs.get(job["id"])["status"], ctx.jobs.lock.locked())))
    job = ctx.jobs.make(tmp_path / "x.epub", "x.epub", "af_heart", 1.0)
    ctx.jobs.submit(job)  # the worker isn't started, so it stays queued
    ctx.jobs.cancel(job["id"])
    assert seen == [("cancelled", "cancelled", False)]


def test_ctx07_one_failed_item_does_not_end_the_worker(capsys):
    done = threading.Event()

    def handle(item):
        if item == "bad":
            raise OSError("disk full")
        done.set()

    worker = Worker(handle)
    worker.start()
    worker.start()  # a second start changes nothing
    worker.put("bad")
    worker.put("good")
    assert done.wait(5) and worker.close(5)
    assert "disk full" in capsys.readouterr().err
