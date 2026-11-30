"""Engines own their code (D-052): discovered from desktop/tts/, their Settings assets served generically.
IDs: ENG-xx in desktop/docs/test-cases.md."""
import ast
import re
import threading
import time

import numpy as np
import pytest

from desktop import PROJECT
from desktop.core import assets
from desktop.paths import DataPaths
from desktop.tts import backend
from tests.test_api import _approve
from tests.test_server import STORY, V1, _upload, _wait, api  # noqa: F401 - api is a fixture

TTS = PROJECT / "desktop" / "tts"
ENGINE_MODULES = ("kokoro", "piper", "azure", "piper_voices", "models")


class Downloads:
    """The fake engine's asset state, kept outside the backend like a real engine keeps it in its module."""

    def __init__(self):
        self.have: set[str] = set()
        self.installing: str | None = None
        self.gate = threading.Event()

    def download(self, asset_id):
        self.gate.wait(5)
        self.have.add(asset_id)
        self.installing = None


class NewTTS(backend.Backend):
    """A made-up engine that exists only as an EngineInfo: no server, API or page code knows it. Each voice is an
    asset to download; with none, it has no voices."""

    id, name, sample_rate = "new", "New TTS", 16000
    state = Downloads()
    VOICES = {"nx_one": "female", "nx_two": "male"}

    def languages(self):
        return ["en"] if self.state.have else []

    def voices(self, lang=None):
        return [assets.Voice(v, "en", g) for v, g in self.VOICES.items()
                if v in self.state.have and lang in (None, "en")]

    def default_voice(self, lang):
        ids = self.voice_ids(lang)
        return ids[0] if ids else ""

    def synth(self, text, voice, speed=1.0):
        return np.full(len(text) * self.sample_rate // 100, 0.1, dtype=np.float32)

    def no_voices_message(self):
        return "New TTS: download a voice first"

    def sample_name(self, voice, digest):
        return f"newtts_{voice}_{digest}.m4a"

    def asset_groups(self):
        s = self.state
        rows = tuple(assets.Asset(id=v, language="en", voice=assets.Voice(v, "en", g), installed=v in s.have,
                                   installing=s.installing == v, total_bytes=1000, voices=(v,),
                                   facts=(assets.Fact(text="test"),))
                     for v, g in self.VOICES.items())
        return [assets.AssetGroup(id="voices", kind="download", title_key="t", about_key="a", assets=rows)]

    def install_asset(self, asset_id):
        if asset_id not in self.VOICES:
            raise assets.AssetNotFound(asset_id)
        if self.state.installing:
            raise assets.AssetBusy("one at a time")
        if asset_id in self.state.have:
            return
        self.state.installing = asset_id
        threading.Thread(target=self.state.download, args=(asset_id,), daemon=True).start()

    def delete_asset(self, asset_id):
        if asset_id not in self.VOICES:
            raise assets.AssetNotFound(asset_id)
        if asset_id == "nx_one" and asset_id in self.state.have and len(self.state.have) == 1:
            raise assets.AssetRefused("keep one")
        self.state.have.discard(asset_id)


@pytest.fixture
def new_engine(monkeypatch):
    NewTTS.state = Downloads()
    monkeypatch.setitem(backend.engines(), "new", backend.EngineInfo("new", "New TTS", NewTTS, order=99))
    monkeypatch.delenv(backend.ENV, raising=False)
    return NewTTS.state


def test_eng01_engines_are_discovered_from_their_modules():
    """Every desktop/tts/ module that sets ENGINE is an engine, and nothing else: a new engine is a new file."""
    declared = set()
    for f in TTS.glob("*.py"):
        for node in ast.parse(f.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "ENGINE" for t in node.targets):
                declared.add(f.stem)
    assert declared == {"kokoro", "azure", "piper"}
    found = backend.engines()
    assert [k for k in found if k in declared] == ["kokoro", "azure", "piper"]  # in their order
    assert all(isinstance(e, backend.EngineInfo) and e.id == k for k, e in found.items())
    assert found["azure"].note_key == "engine.azure.note" and found["kokoro"].note_key is None


def test_eng02_backend_defaults_have_no_assets(tmp_path):
    b = backend.Backend(DataPaths(tmp_path))
    b.id, b.name = "x", "X"
    assert b.asset_groups() == []
    with pytest.raises(assets.AssetNotFound):
        b.install_asset("a")
    with pytest.raises(assets.AssetNotFound):
        b.delete_asset("a")
    assert b.no_voices_message() == "X has no voices" and b.sample_name("v", "d1") == "x-v-d1.m4a"


def test_eng03_unknown_engine_and_engine_without_assets(api):  # noqa: F811
    assert api.get(f"{V1}/engines/nope/assets").status_code == 404
    assert api.post(f"{V1}/engines/nope/assets/x").status_code == 404
    assert api.get(f"{V1}/engines/azure/assets").json() == {"engine": "azure", "groups": []}
    assert api.post(f"{V1}/engines/azure/assets/x").status_code == 404
    assert api.delete(f"{V1}/engines/azure/assets/x").status_code == 404


def test_eng04_a_new_engine_needs_no_server_or_page_code(api, new_engine):  # noqa: F811
    """A made-up engine, registered only through engines(): picked, its voices downloaded, a book converted."""
    url = f"{V1}/engines/new/assets"
    s = api.get(f"{V1}/settings/tts").json()
    assert {"id": "new", "name": "New TTS", "available": True, "reason": None, "note_key": None} in s["backends"]
    assert api.put(f"{V1}/settings/tts", json={"backend": "new"}).status_code == 200

    draft_id = _upload(api, "story.txt", STORY.encode())  # cleaning needs no voice
    _wait(api, draft_id, "review")
    r = api.post(f"{V1}/drafts/{draft_id}/approve", json={})
    assert r.status_code == 400 and r.json()["detail"] == "New TTS: download a voice first"  # its own message

    (group,) = api.get(url).json()["groups"]
    assert group["kind"] == "download" and [a["id"] for a in group["assets"]] == ["nx_one", "nx_two"]
    assert group["assets"][0]["facts"] == [{"key": None, "params": {}, "text": "test"}]
    r = api.post(f"{url}/nx_one")
    assert r.status_code == 200 and r.json()["groups"][0]["assets"][0]["installing"] is True
    assert api.post(f"{url}/nx_two").status_code == 409  # AssetBusy
    new_engine.gate.set()
    for _ in range(100):
        if new_engine.installing is None:
            break
        time.sleep(0.02)
    assert api.get(url).json()["groups"][0]["assets"][0]["installed"] is True
    assert api.get(f"{V1}/info").json()["voices"] == ["nx_one"]
    assert api.post(f"{url}/nope").status_code == 404

    assert api.get(f"{V1}/voices/nx_one/sample").status_code == 200
    assert list(api.ctx.paths.samples.glob("newtts_nx_one_*.m4a"))  # its own sample file name
    d = _approve(api, draft_id)
    assert api.get(f"{V1}/books/{d['book_id']}").json()["voice"] == "nx_one"

    api.ctx.jobs.jobs["x"] = {"status": "queued", "voice": "nx_one"}
    r = api.delete(f"{url}/nx_one")
    assert r.status_code == 409 and "cancel it first" in r.json()["detail"]  # in use: the server's check
    del api.ctx.jobs.jobs["x"]
    r = api.delete(f"{url}/nx_one")
    assert r.status_code == 400 and r.json()["detail"] == "keep one"  # AssetRefused
    assert api.delete(f"{url}/nope").status_code == 404


def test_eng05_assets_of_an_engine_not_in_use(api, new_engine):  # noqa: F811
    """Settings can manage an engine's assets while another engine converts; the one in use is left alone."""
    before = api.ctx.speech.tts
    new_engine.have.add("nx_two")
    r = api.delete(f"{V1}/engines/new/assets/nx_two")
    assert r.status_code == 200 and "nx_two" not in new_engine.have
    assert api.ctx.speech.tts is before


def _code_lines(path):
    """The file without comments and docstrings: what runs."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".py":
        tree = ast.parse(text)
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if isinstance(body, list) and body and isinstance(body[0], ast.Expr) \
                    and isinstance(getattr(body[0], "value", None), ast.Constant) \
                    and isinstance(body[0].value.value, str):
                body.pop(0)  # docstrings
        return ast.unparse(tree)  # also drops comments
    return re.sub(r"//[^\n]*|<!--.*?-->", "", text, flags=re.S)


def test_eng06_server_and_page_know_no_engine():
    """Adding a TTS or OCR engine needs no change to the server or the page: neither names one or imports one."""
    files = [*sorted((PROJECT / "desktop" / "server").glob("*.py")), PROJECT / "desktop" / "web" / "app.js",
             PROJECT / "desktop" / "web" / "index.html"]
    for f in files:
        code = _code_lines(f)
        assert not re.search(r"""["'`]\s*(kokoro|piper|azure|ocr-zh|paddleocr)\s*["'`]""", code, re.I), f.name
        assert not re.search(r"#(zhbox|kokorobox|piperbox|ttscloud|ocrzhbox)\b|/models/(zh|piper)|kokoro-voices"
                             r"|/ocr/zh|\bocrZh\(", code), f.name
        if f.suffix == ".py":
            assert "zh_install" not in code, f.name
            for mod in ENGINE_MODULES:
                assert not re.search(rf"tts(\.|\s+import\s+)\(?[\w, ]*\b{mod}\b", code), (f.name, mod)
