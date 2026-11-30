"""The server's context (D-056): nothing at import, its own state, and the start order.
IDs: CTX-xx in desktop/docs/test-cases.md."""
import json
import os
import subprocess
import sys
import threading

import pytest

from desktop import PROJECT
from desktop.paths import DataPaths
from desktop.server import app as server_app
from desktop.server import network
from desktop.server.context import AppContext
from desktop.server.worker import Worker
from tests.test_server import STORY, V1, Client, _upload, _wait, api  # noqa: F401 - api is a fixture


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


@pytest.mark.parametrize("args", [["--tts", "nope"], ["--advertise", "http://x"], ["--advertise", "my-pc:9000"]])
def test_ctx04_bad_arguments_change_nothing(monkeypatch, tmp_path, args):
    _interrupted_data(tmp_path)
    (tmp_path / "server-token").write_text("old-token", encoding="utf-8")
    before = _files(tmp_path)
    with pytest.raises(SystemExit):
        _run_main(monkeypatch, tmp_path, "--new-token", *args, run=lambda app, **kw: pytest.fail("started"))
    assert _files(tmp_path) == before


def test_ctx05_the_draft_is_queued_before_the_worker_gets_its_job(api, monkeypatch):  # noqa: F811
    """A fast worker's "converting" must not be overwritten by approve()'s "queued"."""
    ctx, seen = api.ctx, []
    real = ctx.jobs.submit

    def submit(job):
        draft = ctx.drafts.get(job["draft_id"])
        seen.append((draft["status"], draft["job_id"] == job["id"]))
        real(job)

    monkeypatch.setattr(ctx.jobs, "submit", submit)
    draft_id = _upload(api, "story.txt", STORY.encode())
    _wait(api, draft_id, "review")
    assert api.post(f"{V1}/drafts/{draft_id}/approve", json={}).status_code == 200
    assert seen == [("queued", True)]
    _wait(api, draft_id, "done")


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
