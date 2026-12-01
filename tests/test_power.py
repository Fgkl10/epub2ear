"""The PC stays awake while books are cleaned or converted (D-070).
IDs: PWR-xx in desktop/docs/test-cases.md. No test here asks the real Windows."""
import ctypes
import threading
import time

import pytest

from desktop.paths import DataPaths
from desktop.server import jobs, power
from desktop.server.context import AppContext
from desktop.server.worker import Worker
from tests.helpers import STORY, V1, Client, RecordingTTS, upload_draft, wait_draft


class Recorder:
    """Stands in for keep_awake(): (on, thread) for each call."""

    def __init__(self):
        self.calls = []

    def __call__(self, on):
        self.calls.append((on, threading.current_thread()))

    def states(self):
        return [on for on, _ in self.calls]

    def wait_off(self):
        """Wait until the last call was "off" (it comes just after the item's own result)."""
        end = time.time() + 5
        while time.time() < end:
            if self.calls and not self.calls[-1][0]:
                return
            time.sleep(0.01)
        pytest.fail(f"never turned off: {self.states()}")


def test_pwr01_awake_until_the_queue_is_empty():
    awake, seen = Recorder(), []
    worker = Worker(lambda item: seen.append((item, awake.states(), threading.current_thread())), awake)
    worker.put("a")  # both wait before the thread starts, so "b" is queued while "a" runs
    worker.put("b")
    assert awake.calls == []  # nothing runs yet, and put() is called in another thread
    worker.start()
    awake.wait_off()
    assert [(item, states) for item, states, _ in seen] == [("a", [True]), ("b", [True])]
    assert awake.states() == [True, False]
    # Windows keeps the request per thread: all of it happens in the worker's
    assert {t for _, t in awake.calls} == {seen[0][2]} != {threading.current_thread()}
    worker.put("c")  # an idle worker turns it on again
    end = time.time() + 5
    while len(awake.calls) < 4 and time.time() < end:
        time.sleep(0.01)
    assert awake.states() == [True, False, True, False]
    assert worker.close(5) and awake.states() == [True, False, True, False]


def test_pwr02_off_after_a_failed_item(capsys):
    awake = Recorder()

    def handle(item):
        raise OSError("disk full")

    worker = Worker(handle, awake)
    worker.put("bad")
    worker.start()
    awake.wait_off()
    assert awake.states() == [True, False] and worker.close(5)
    assert "disk full" in capsys.readouterr().err


def test_pwr02_off_when_the_thread_ends_with_items_queued():
    awake, running, go = Recorder(), threading.Event(), threading.Event()

    def handle(item):
        running.set()
        assert go.wait(5)

    worker = Worker(handle, awake)
    worker.put("a")
    worker.put("b")
    worker.start()
    assert running.wait(5)
    assert not worker.close(0.05)  # "a" still runs, and "b" will be skipped
    go.set()
    assert worker.close(5)
    assert awake.states() == [True, False]


def test_pwr07_stays_awake_a_while_after_the_last_item():
    awake, done = Recorder(), threading.Semaphore(0)
    worker = Worker(lambda item: done.release(), awake, linger_s=2)
    worker.start()
    for item in "ab":  # "b" comes while it lingers: the request just goes on
        worker.put(item)
        assert done.acquire(timeout=5)
        time.sleep(0.5)
        assert awake.states() == [True]
    ended = time.monotonic()
    awake.wait_off()
    assert time.monotonic() - ended > 1.2  # the wait started again after "b": else at most 1 s is left
    worker.put("c")
    assert done.acquire(timeout=5) and awake.states() == [True, False, True]
    assert worker.close(5)  # doesn't wait for the rest of the linger time
    assert awake.states() == [True, False, True, False]
    assert len({t for _, t in awake.calls}) == 1


def test_pwr07_only_conversions_linger(monkeypatch, tmp_path):
    assert jobs.AWAKE_AFTER_S == 30 * 60
    awake = Recorder()
    monkeypatch.setattr(power, "keep_awake", awake)
    ctx = AppContext(DataPaths(tmp_path))
    ctx.speech.tts = RecordingTTS(ctx.paths)
    with Client(ctx) as client:
        draft_id = upload_draft(client, "story.txt", STORY.encode())
        wait_draft(client, draft_id, "review")
        awake.wait_off()  # cleaning ends its request at once
        assert client.post(f"{V1}/drafts/{draft_id}/approve", json={}).status_code == 200
        wait_draft(client, draft_id, "done")
        time.sleep(0.3)
        assert awake.states() == [True, False, True]  # still awake for the phone
    assert ctx.close() and awake.states() == [True, False, True, False]


def test_pwr03_cleaning_and_converting_each_keep_it_awake(monkeypatch, tmp_path):
    awake = Recorder()
    monkeypatch.setattr(jobs, "AWAKE_AFTER_S", 0)
    monkeypatch.setattr(power, "keep_awake", awake)
    ctx = AppContext(DataPaths(tmp_path))
    ctx.speech.tts = RecordingTTS(ctx.paths)
    with Client(ctx) as client:
        draft_id = upload_draft(client, "story.txt", STORY.encode())
        wait_draft(client, draft_id, "review")
        awake.wait_off()
        assert awake.states() == [True, False]
        assert client.post(f"{V1}/drafts/{draft_id}/approve", json={}).status_code == 200
        wait_draft(client, draft_id, "done")
        awake.wait_off()
    assert ctx.close()
    assert awake.states() == [True, False, True, False]
    cleaning, converting = awake.calls[:2], awake.calls[2:]
    assert cleaning[0][1] is cleaning[1][1] and converting[0][1] is converting[1][1]
    assert cleaning[0][1] is not converting[0][1]


def test_pwr04_off_after_a_job_cancelled_while_queued(monkeypatch, tmp_path):
    awake = Recorder()
    monkeypatch.setattr(jobs, "AWAKE_AFTER_S", 0)
    monkeypatch.setattr(power, "keep_awake", awake)
    ctx = AppContext(DataPaths(tmp_path))
    job = ctx.jobs.make(tmp_path / "x.epub", "x.epub", "af_heart", 1.0)
    ctx.jobs.submit(job)
    ctx.jobs.cancel(job["id"])  # in this thread, before the worker starts
    assert awake.calls == []
    ctx.jobs.start()
    awake.wait_off()
    assert awake.states() == [True, False] and ctx.close()
    assert ctx.jobs.get(job["id"])["status"] == "cancelled"


class FakeKernel32:
    def __init__(self, result):
        self.flags = []

        def set_state(flags):
            self.flags.append(flags)
            return result

        self.SetThreadExecutionState = set_state


@pytest.mark.parametrize("result", [power.ES_CONTINUOUS, 0])
def test_pwr05_the_flags_and_a_failed_call(monkeypatch, capsys, result):
    fake = FakeKernel32(result)
    monkeypatch.setattr(power.sys, "platform", "win32")
    monkeypatch.setattr(ctypes, "WinDLL", lambda name: fake, raising=False)  # Linux has no WinDLL
    power.keep_awake(True)
    assert fake.SetThreadExecutionState.argtypes == [ctypes.c_uint]
    assert fake.SetThreadExecutionState.restype is ctypes.c_uint
    power.keep_awake(False)
    assert fake.flags == [0x80000001, 0x80000000]  # the screen may turn off: no ES_DISPLAY_REQUIRED
    assert ("Couldn't" in capsys.readouterr().out) == (result == 0)


def test_pwr05_a_missing_api_is_only_printed(monkeypatch, capsys):
    def no_dll(name):
        raise OSError("not found")

    monkeypatch.setattr(power.sys, "platform", "win32")
    monkeypatch.setattr(ctypes, "WinDLL", no_dll, raising=False)
    power.keep_awake(True)
    assert "may sleep" in capsys.readouterr().out


def test_pwr06_nothing_on_other_systems(monkeypatch, capsys):
    monkeypatch.setattr(power.sys, "platform", "linux")
    monkeypatch.setattr(ctypes, "WinDLL", lambda name: pytest.fail("called"), raising=False)
    power.keep_awake(True)
    power.keep_awake(False)
    assert capsys.readouterr().out == ""
