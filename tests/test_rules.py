"""The convert rules, statuses and error codes (D-057). IDs: RULE-xx in desktop/docs/test-cases.md."""
import json
import re
import threading

import pytest

from desktop import PROJECT
from desktop.server import rules
from desktop.server.status import DraftStage, DraftStatus, ErrorCode, JobStatus
from tests.helpers import STORY, V1, approve_draft, upload_draft, wait_draft

APP_JS = PROJECT / "desktop" / "web" / "app.js"
STATUSES_KT = PROJECT / "android" / "app" / "src" / "main" / "java" / "app" / "ebookaudio" / "api" / "Statuses.kt"


def _draft(status="review", chapters=4, last=None, job_id="j", book_id="b"):
    return {"status": status, "chapters": chapters, "last_chapters": last, "job_id": job_id, "book_id": book_id}


def test_rule01_statuses_behave_like_their_text():
    for enum in (DraftStatus, DraftStage, JobStatus, ErrorCode):
        for member in enum:
            assert member == member.value and f"{member}" == str(member) == member.value
            assert member.value in {member} and member in {member.value}  # a set or dict finds either
            assert json.dumps(member) == f'"{member.value}"'


def test_rule02_every_status_is_in_one_stage():
    assert {s: rules.stage(s) for s in DraftStatus} == {
        "cleaning": "cleaning", "error": "cleaning", "review": "ready",
        "queued": "converting", "converting": "converting", "done": "converting"}
    assert rules.stage("review") == DraftStage.READY  # plain text too, as read from draft.json


def test_rule03_default_chapters():
    assert rules.default_chapters(4, [], None, "review") == [1, 2, 3, 4]
    assert rules.default_chapters(4, [1, 2], None, "review") == [3, 4]
    # an interrupted run is back in review: only the chapters it was doing, minus the finished ones
    assert rules.default_chapters(4, [2], [2, 3], "review") == [3]
    # after a finished run the last approval doesn't narrow them
    assert rules.default_chapters(4, [1, 2, 3], [3], "done") == [4]
    assert rules.default_chapters(4, [1, 2, 3, 4], None, "review") == []
    assert rules.default_chapters(0, [], None, "cleaning") == []


def test_rule04_actions_per_status():
    def on(status, converted=(), **kw):
        actions = rules.draft_fields(_draft(status, **kw), list(converted))["actions"]
        return {name for name, allowed in actions.items() if allowed}

    assert on("cleaning") == set()
    assert on("error") == {"discard"}
    assert on("review") == {"convert", "approve", "review", "discard"}
    assert on("review", converted=[1, 2, 3, 4]) == {"approve", "review", "discard"}  # nothing new: only Review
    assert on("queued") == on("converting") == {"cancel"}
    assert on("queued", job_id=None) == set()
    assert on("done") == {"approve", "review", "listen", "discard"}
    assert on("done", book_id=None) == {"approve", "review", "discard"}


def test_rule05_jobs_shown_and_cancellable():
    def fields(status, age):
        return rules.job_fields({"status": status, "created": 10_000 - age}, now=10_000)

    for status in ("queued", "running", "error"):
        assert fields(status, 9_000)["visible"], status
    for status in ("done", "cancelled"):
        assert fields(status, 60)["visible"] and not fields(status, 700)["visible"], status
    assert {s for s in JobStatus if fields(s, 0)["actions"]["cancel"]} == {"queued", "running"}


class _Voices:
    """The Backend methods the voice rules use."""
    own = {"en": ["af_heart", "bm_george"], "zh": ["zf_xiaoxiao", "zm_yunxi"]}

    def languages(self):
        return list(self.own)

    def voice_language(self, voice):
        return next((lang for lang, ids in self.own.items() if voice in ids), None)

    def default_voice(self, lang):
        return self.own[lang][0]


def test_rule06_start_voice():
    voices = _Voices()
    assert rules.start_voice(voices, "bm_george", "en") == "bm_george"  # chapters added to a book keep its voice
    assert rules.start_voice(voices, "bm_george", "zh") == "zf_xiaoxiao"  # another language
    assert rules.start_voice(voices, "gone", "en") == "af_heart"  # no longer offered
    assert rules.start_voice(voices, None, "en") is None  # no book yet: the client's remembered voice
    assert rules.start_voice(voices, "bm_george", "fr") is None  # the engine doesn't read this language

    class NoList(_Voices):
        def voice_language(self, voice):
            raise RuntimeError("no voice list")

    class NoVoices(_Voices):
        own = {}

        def languages(self):
            return ["en"]

        def default_voice(self, lang):
            return ""  # Piper before its first download (D-050)

    assert rules.start_voice(NoList(), "x", "en") is None
    assert rules.start_voice(NoVoices(), "x", "en") is None


def test_rule15_the_voice_for_a_language():
    voices = _Voices()
    assert rules.pick_voice(voices, "en", []) == "af_heart"  # nothing remembered: the default
    assert rules.pick_voice(voices, "zh", ["bm_george", "zm_yunxi"]) == "zm_yunxi"  # remembered for each language
    assert rules.pick_voice(voices, "en", ["bm_george", "af_heart"]) == "bm_george"  # the first one wins
    assert rules.pick_voice(voices, "en", ["en_US-lessac", ""]) == "af_heart"  # another engine's voice


def test_rule15_clients_ask_for_the_voice(api, monkeypatch):
    def ask(lang, *prefer):
        r = api.get(f"{V1}/voices/start", params={"lang": lang, "prefer": prefer})
        assert r.status_code == 200, r.text
        return r.json()["language"], r.json()["voice"]

    assert ask("en") == ("en", "af_heart") and ask("zh") == ("zh", "zf_xiaoxiao")
    assert ask("zh", "bm_george", "zm_yunxi") == ("zh", "zm_yunxi")
    assert ask("en", "bm_george", "zm_yunxi") == ("en", "bm_george")
    assert ask("ja", "zm_yunxi", "bm_george") == ("en", "bm_george")  # not offered: the first language
    assert api.get(f"{V1}/voices/start").status_code == 422
    backend = api.ctx.speech.backend()
    monkeypatch.setattr(backend, "languages", lambda: [])  # Piper before a download
    monkeypatch.setattr(backend, "default_voice", lambda lang: "")
    assert ask("zh") == ("zh", "")


def test_rule15_the_clients_have_no_rule_of_their_own():
    js = APP_JS.read_text(encoding="utf-8")
    kt = "".join(f.read_text(encoding="utf-8") for f in (STATUSES_KT.parents[1] / "convert").glob("*.kt"))
    assert "/voices/start" in js and "startVoice(" in kt
    assert "default_voice" not in js and "defaultVoice" not in kt


def test_rule07_the_api_sends_the_rules(api):
    draft_id = upload_draft(api, "story.txt", STORY.encode())
    d = wait_draft(api, draft_id, "review")
    assert (d["stage"], d["default_chapters"]) == ("ready", [1, 2])
    assert d["actions"]["convert"] and (d["start_voice"], d["start_speed"]) == (None, None)

    d = approve_draft(api, draft_id, chapters=[2], voice="bf_emma", speed=1.2)
    assert (d["stage"], d["default_chapters"], d["last_chapters"]) == ("converting", [1], [2])
    assert d["actions"]["listen"] and not d["actions"]["convert"]
    assert (d["start_voice"], d["start_speed"]) == ("bf_emma", 1.2)
    [listed] = api.get(f"{V1}/drafts").json()
    for key in ("stage", "default_chapters", "actions", "converted"):  # the list and the detail agree
        assert listed[key] == d[key], key
    [job] = api.get(f"{V1}/jobs").json()
    assert job["visible"] is True and job["actions"] == {"cancel": False}


def test_rule08_every_chapter_listed_is_all(api):
    """Clients send the list they show; the draft is saved as when the client sends null."""
    draft_id = upload_draft(api, "story.txt", STORY.encode())
    wait_draft(api, draft_id, "review")
    d = approve_draft(api, draft_id, chapters=[2, 1])
    assert d["converted"] == [1, 2] and d["last_chapters"] is None
    for bad in ([], [1, 1], [1, 3]):
        assert api.post(f"{V1}/drafts/{draft_id}/approve", json={"chapters": bad}).status_code == 400, bad


def test_rule09_actions_match_what_the_server_accepts(api, monkeypatch):
    """For every status: the write routes refuse exactly what `actions` says can't be done."""
    draft_id = upload_draft(api, "story.txt", STORY.encode())
    wait_draft(api, draft_id, "review")
    drafts, jobs = api.ctx.drafts, api.ctx.jobs
    monkeypatch.setattr(jobs, "submit", lambda job: None)
    monkeypatch.setattr(jobs, "cancel", lambda job_id: {
        "id": job_id, "file": "", "voice": "", "speed": 1.0, "status": "cancelled", "done": 0, "total": 0,
        "message": "", "book_id": None, "error": None, "created": 0, "draft_id": None,
        "visible": True, "actions": {"cancel": False}})
    calls = {"approve": lambda: api.post(f"{V1}/drafts/{draft_id}/approve", json={}),
             "cancel": lambda: api.post(f"{V1}/drafts/{draft_id}/cancel"),
             "discard": lambda: api.delete(f"{V1}/drafts/{draft_id}")}  # last: it removes the draft
    monkeypatch.setattr("desktop.server.drafts.shutil.rmtree", lambda *a, **k: None)
    saved = dict(drafts.get(draft_id))
    for status in DraftStatus:
        for name, call in calls.items():
            drafts.drafts[draft_id] = {**saved, "status": status, "job_id": "j"}
            allowed = api.get(f"{V1}/drafts/{draft_id}").json()["actions"][name]
            r = call()
            assert r.status_code == (200 if allowed else 409), (status, name, r.text)
            if not allowed:
                assert r.json()["code"] == "conflict"


def test_rule10_error_codes(api):
    r = api.post(f"{V1}/drafts/cleaned", files={"file": ("story.txt", STORY.encode())})
    assert r.status_code == 400 and r.json() == {
        "detail": "Not a cleaned book (.std.epub): clean it on the Clean page first.", "code": "not_cleaned"}
    r = api.post(f"{V1}/drafts", files={"file": ("a.docx", b"x")})
    assert (r.status_code, r.json()["code"]) == (400, "invalid")
    assert api.get(f"{V1}/books/nope").json()["code"] == "not_found"
    schema = api.get("/openapi.json").json()["components"]["schemas"]
    assert set(schema["ErrorCode"]["enum"]) == {c.value for c in ErrorCode}
    assert set(schema["Error"]["required"]) == {"detail", "code"}


def test_rule11_reading_a_draft_survives_a_voice_list_that_fails(api, monkeypatch):
    draft_id = upload_draft(api, "story.txt", STORY.encode())
    wait_draft(api, draft_id, "review")
    approve_draft(api, draft_id)

    def fail(*args):
        raise RuntimeError("no network")

    monkeypatch.setattr(api.ctx.speech.backend(), "voice_language", fail)
    r = api.get(f"{V1}/drafts/{draft_id}")
    assert r.status_code == 200 and r.json()["start_voice"] is None and r.json()["start_speed"] == 1.0
    r = api.get(f"{V1}/voices/start", params={"lang": "en", "prefer": "af_heart"})
    assert r.status_code == 503 and r.json()["detail"] == "no network"


def test_rule12_a_job_can_be_cancelled_while_it_is_active(api, monkeypatch):
    started, go_on = threading.Event(), threading.Event()

    def build(*args, **kwargs):
        started.set()
        assert go_on.wait(30)
        raise RuntimeError("stopped by the test")

    monkeypatch.setattr("desktop.server.jobs.build_book", build)
    draft_id = upload_draft(api, "story.txt", STORY.encode())
    wait_draft(api, draft_id, "review")
    job_id = api.post(f"{V1}/drafts/{draft_id}/approve", json={}).json()["job_id"]
    try:
        assert started.wait(30)
        job = api.get(f"{V1}/jobs/{job_id}").json()
        assert job["status"] == "running" and job["actions"]["cancel"] and job["visible"]
        assert api.get(f"{V1}/drafts/{draft_id}").json()["actions"]["cancel"]
    finally:
        go_on.set()
    d = wait_draft(api, draft_id, "review")
    assert d["error"] == "stopped by the test" and not d["actions"]["cancel"]
    r = api.post(f"{V1}/jobs/{job_id}/cancel")
    assert (r.status_code, r.json()["code"]) == (409, "conflict")


# ---------------------------------------------------------------- the clients' copies of the values

def _js(name):
    m = re.search(rf"const {name} = Object\.freeze\(\{{(.*?)\}}\)", APP_JS.read_text(encoding="utf-8"), re.S)
    assert m, f"{name} in app.js"
    return dict(re.findall(r"(\w+): '(\w+)'", m.group(1)))


def _kotlin(name):
    m = re.search(rf"enum class {name} \{{(.*?)\n\}}", STATUSES_KT.read_text(encoding="utf-8"), re.S)
    assert m, f"{name} in Statuses.kt"
    values = {key: value for value, key in re.findall(r'@SerialName\("(\w+)"\) (\w+)', m.group(1))}
    assert re.search(r"^\s*UNKNOWN,?$", m.group(1), re.M), f"{name} needs UNKNOWN for a newer PC's values"
    return values


@pytest.mark.parametrize("enum, js", [(DraftStatus, "DRAFT"), (DraftStage, "STAGE"), (JobStatus, "JOB")])
def test_rule13_clients_mirror_the_statuses(enum, js):
    values = {m.name: m.value for m in enum}
    assert _js(js) == values
    assert _kotlin(enum.__name__) == values


def test_rule14_clients_check_codes_not_text():
    js = APP_JS.read_text(encoding="utf-8")
    assert f"const NOT_CLEANED = '{ErrorCode.NOT_CLEANED}'" in js
    kt = STATUSES_KT.read_text(encoding="utf-8")
    assert f'const val NOT_CLEANED = "{ErrorCode.NOT_CLEANED}"' in kt
    sources = [js] + [f.read_text(encoding="utf-8") for f in STATUSES_KT.parents[1].rglob("*.kt")]
    assert not any("Not a cleaned book" in s for s in sources)
