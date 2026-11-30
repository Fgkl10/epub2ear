"""The Piper backend and its voices (D-050), offline: a fake `piper` module and a fake Hugging Face download."""
import json
import re
import sys
import threading
import time
import types

import numpy as np
import pytest

from desktop.core.background import BackgroundInstall
from desktop.paths import DataPaths
from desktop.tts import backend, piper, piper_voices
from tests.test_api import _approve
from tests.test_server import STORY, V1, _upload, _wait, api  # noqa: F401 - api is a fixture

AMY, HIFI, CHAOWEN = "en_US-amy-medium", "en_US-hifi_tts_92-medium", "zh_CN-chaowen-medium"


class FakeVoice:
    """Stands in for piper.PiperVoice: a flat tone, 10 ms per character times the length scale."""

    loads: list = []
    said: list = []

    def __init__(self, config_path):
        cfg = json.loads(open(config_path, encoding="utf-8").read())
        self.config = types.SimpleNamespace(sample_rate=cfg["audio"]["sample_rate"],
                                            length_scale=cfg.get("inference", {}).get("length_scale", 1.0))

    @classmethod
    def load(cls, model, config_path=None, use_cuda=False, download_dir=None):
        cls.loads.append((str(model), use_cuda))
        return cls(config_path)

    def synthesize(self, text, syn_config=None):
        assert syn_config.normalize_audio is False  # Kokoro's level, no per-sentence 0 dB peaks
        FakeVoice.said.append((text, syn_config.length_scale))
        n = int(len(text) * self.config.sample_rate / 100 * syn_config.length_scale)
        yield types.SimpleNamespace(audio_float_array=np.full(n, 0.1, dtype=np.float32),
                                    sample_rate=self.config.sample_rate)


class FakeHub:
    """The Hugging Face cache for rhasspy/piper-voices: `download` writes the file (and can be held back with
    `gate`), `cached` finds it."""

    def __init__(self, root):
        self.root = root
        self.files: dict[str, str] = {}
        self.gate: threading.Event | None = None
        self.fail = False

    def download(self, file):
        if self.gate:
            self.gate.wait(5)
        if self.fail:
            raise OSError("network down")
        return self.put(file)

    def put(self, file, rate=22050):
        p = self.root / file
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"audio": {"sample_rate": rate}, "language": {"code": "en_US"}})
                     if file.endswith(".json") else "onnx", encoding="utf-8")
        self.files[file] = str(p)
        return str(p)

    def cached(self, file):
        p = self.files.get(file)
        return p if p and (self.root / file).exists() else None

    def install(self, voice_id):
        for f in piper_voices.BY_ID[voice_id].files:
            self.put(f)


@pytest.fixture
def hub(monkeypatch, tmp_path):
    h = FakeHub(tmp_path / "hub")
    fake = types.ModuleType("piper")
    fake.PiperVoice, fake.SynthesisConfig = FakeVoice, lambda **kw: types.SimpleNamespace(**kw)
    monkeypatch.setitem(sys.modules, "piper", fake)
    monkeypatch.setattr(piper, "engine_installed", lambda: True)
    monkeypatch.setattr(piper_voices, "_cached", h.cached)
    monkeypatch.setattr(piper_voices, "_hub_download", h.download)
    monkeypatch.delenv(backend.ENV, raising=False)
    FakeVoice.loads, FakeVoice.said = [], []
    monkeypatch.setattr(piper.voices, "job", BackgroundInstall())
    return h


ASSETS = f"{V1}/engines/piper/assets"


def _rows(body):
    """The voices group's rows of an /engines/piper/assets answer."""
    (group,) = body["groups"]
    assert group["id"] == "voices" and group["kind"] == "download"
    return group["assets"]


def _row(api, voice):  # noqa: F811
    return next(v for v in _rows(api.get(ASSETS).json()) if v["id"] == voice)


def _wait_download():
    for _ in range(100):
        if piper.voices.job.item is None:
            break
        time.sleep(0.05)


def _own(name, code="en_GB", rate=22050, config=True):
    model = piper_voices.OWN_DIR / f"{name}.onnx"
    model.write_text("onnx", encoding="utf-8")
    if config:
        model.with_name(model.name + ".json").write_text(
            json.dumps({"audio": {"sample_rate": rate}, "language": {"code": code}}), encoding="utf-8")


def test_tts33_catalog():
    ids = [v.id for v in piper_voices.CATALOG]
    assert len(ids) == len(set(ids)) and set(piper_voices.PREFERRED.values()) <= set(ids)
    for v in piper_voices.CATALOG:
        assert re.fullmatch(r"(en_US|en_GB|zh_CN)-[a-z0-9_]+-(medium|high)", v.id), v.id  # safe in file names
        assert v.gender in ("female", "male") and v.name and v.license and v.size_bytes > 10_000_000
    amy = piper_voices.BY_ID[AMY]
    assert (amy.language, amy.accent, amy.quality) == ("en", "us", "medium")
    assert amy.files == ("en/en_US/amy/medium/en_US-amy-medium.onnx", "en/en_US/amy/medium/en_US-amy-medium.onnx.json")
    assert piper_voices.BY_ID["en_GB-alba-medium"].accent == "gb" and piper_voices.BY_ID[CHAOWEN].accent is None
    assert piper_voices.card_url(amy).endswith("/blob/main/en/en_US/amy/medium/MODEL_CARD")


def test_tts34_not_installed_and_no_voices(tmp_path, monkeypatch):
    monkeypatch.delenv(backend.ENV, raising=False)
    assert backend.unavailable("piper") == piper.NOT_INSTALLED  # conftest: not installed
    with pytest.raises(ValueError, match="requirements-piper.txt"):
        backend.chosen(tmp_path, "piper")
    backend.save_setting(tmp_path, "tts", "piper")  # picked once, uninstalled since: back to Kokoro
    assert backend.chosen(tmp_path) == ("kokoro", None)
    monkeypatch.setattr(piper, "engine_installed", lambda: True)
    assert backend.unavailable("piper") is None  # no voice yet, but it can be picked (to download one)
    assert backend.chosen(tmp_path) == ("piper", None)


def test_tts35_own_voices():
    _own("my voice")  # a space: not safe in a sample file name
    _own("zh_mine", code="zh_CN")
    _own("french", code="fr_FR")  # a language the app doesn't read
    _own("halfway", config=False)  # no .onnx.json
    _own(AMY)  # clashes with a catalog id
    (piper_voices.OWN_DIR / "broken.onnx").write_text("x", encoding="utf-8")
    (piper_voices.OWN_DIR / "broken.onnx.json").write_text("{not json", encoding="utf-8")
    own = piper_voices.own_voices()
    assert [(o.id, o.language, o.accent) for o in own] == [("my_voice", "en", "gb"), ("zh_mine", "zh", None)]


def test_tts36_synth(hub):
    hub.install(AMY)
    _own("lowvoice", code="en_US", rate=16000)
    b = piper.PiperBackend(DataPaths.from_env())
    assert b.voice_ids() == [AMY, "lowvoice"] and b.languages() == ["en"]
    assert b.default_voice("en") == AMY  # the preferred hifi_tts_92 isn't downloaded
    assert b.voice(AMY).public() == {"id": AMY, "gender": "female", "accent": "us", "name": "Amy", "number": None,
                                     "traits": []}
    assert b.voice("lowvoice").gender == ""
    one = b.synth("Hello there.", AMY, 1.0)
    fast = b.synth("Hello there.", AMY, 2.0)
    assert one.dtype == np.float32 and len(one) == 12 * 22050 // 100 and len(fast) == len(one) // 2
    assert [s[1] for s in FakeVoice.said] == [1.0, 0.5]  # speed 2 = half the phoneme length
    low = b.synth("Hello there.", "lowvoice")  # made at 16 kHz, raised to 22.05 kHz
    assert len(low) == round(12 * 16000 // 100 * 22050 / 16000)
    assert len(FakeVoice.loads) == 2 and all(not cuda for _, cuda in FakeVoice.loads)  # each voice loaded once
    assert len(b.synth("   ", AMY)) == 0
    b.unload()
    b.synth("Again.", AMY)
    assert len(FakeVoice.loads) == 3
    with pytest.raises(RuntimeError, match="isn't installed"):
        b.synth("Hi.", HIFI)
    assert b.cache_key(AMY, 1.0, "x") == f"piper|{AMY}|1.0|x"


def test_tts37_chinese_reads_simplified(hub):
    pytest.importorskip("opencc")
    hub.install(CHAOWEN)
    b = piper.PiperBackend(DataPaths.from_env())
    b.synth("這個問題。", CHAOWEN)
    assert FakeVoice.said[-1][0] == "这个问题。"


def test_tts38_download_and_delete_on_the_page(api, hub):  # noqa: F811
    body = api.get(ASSETS).json()
    rows = _rows(body)
    assert body["groups"][0]["status_key"] == "engine.piper.none"  # no voice yet
    assert not any(v["installed"] for v in rows) and len(rows) == len(piper_voices.CATALOG)
    amy = rows[0]
    assert amy["id"] == AMY and amy["voice"]["name"] == "Amy" and amy["voice"]["gender"] == "female"
    assert amy["link"].endswith("/MODEL_CARD") and amy["voices"] == [AMY] and amy["deletable"]
    assert [f["text"] or f["key"] for f in amy["facts"]] == ["medium", "assets.size", "engine.piper.license"]
    assert api.get(f"{V1}/settings/tts").json()["backends"][2] == {
        "id": "piper", "name": "Piper", "available": True, "reason": None, "note_key": None}  # pickable, no voice

    hub.gate = threading.Event()
    r = api.post(f"{ASSETS}/{AMY}")
    assert r.status_code == 200 and next(v for v in _rows(r.json()) if v["id"] == AMY)["installing"]
    r = api.post(f"{ASSETS}/{HIFI}")  # one download at a time
    assert r.status_code == 409 and "Another Piper voice" in r.json()["detail"]
    hub.gate.set()
    _wait_download()
    amy = _row(api, AMY)
    assert amy["installed"] and not amy["installing"] and amy["error"] is None
    assert api.get(ASSETS).json()["groups"][0]["status_key"] is None

    assert api.post(f"{ASSETS}/nope").status_code == 404
    _own("mine")
    mine = _row(api, "mine")
    assert mine["voice"] is None and mine["label_key"] == "engine.piper.own" and not mine["deletable"]
    r = api.delete(f"{ASSETS}/mine")
    assert r.status_code == 400 and "models/piper" in r.json()["detail"]
    api.ctx.jobs.jobs["x"] = {"status": "running", "voice": AMY}
    assert api.delete(f"{ASSETS}/{AMY}").status_code == 409
    del api.ctx.jobs.jobs["x"]
    r = api.delete(f"{ASSETS}/{AMY}")
    assert r.status_code == 200 and not next(v for v in _rows(r.json()) if v["id"] == AMY)["installed"]
    assert not (hub.root / piper_voices.BY_ID[AMY].files[0]).exists()

    hub.fail = True  # a failed download is shown on its row
    api.post(f"{ASSETS}/{HIFI}")
    _wait_download()
    hifi = _row(api, HIFI)
    assert not hifi["installed"] and "network down" in hifi["error"]


def test_tts39_no_engine_no_download(api):  # noqa: F811
    assert api.get(ASSETS).json() == {"engine": "piper", "groups": []}
    r = api.post(f"{ASSETS}/{AMY}")
    assert r.status_code == 400 and "requirements-piper.txt" in r.json()["detail"]


def test_tts40_convert_with_piper(api, hub):  # noqa: F811
    hub.install(HIFI)
    _own("mine", code="en_US")
    r = api.put(f"{V1}/settings/tts", json={"backend": "piper"})
    assert r.status_code == 200 and r.json()["backend"] == "piper"
    info = api.get(f"{V1}/info").json()
    assert info["default_voice"] == HIFI and [lang["code"] for lang in info["languages"]] == ["en"]
    en = info["languages"][0]
    assert en["voices"] == [HIFI, "mine"] and [d["id"] for d in en["voice_details"]] == [HIFI]  # own: no details
    assert api.get(f"{V1}/voices/mine/sample").status_code == 200
    assert list(api.ctx.paths.samples.glob("piper-mine-*.m4a"))
    draft_id = _upload(api, "story.txt", STORY.encode())
    _wait(api, draft_id, "review")
    d = _approve(api, draft_id, voice="mine")
    book = api.get(f"{V1}/books/{d['book_id']}").json()
    assert book["voice"] == "mine" and book["chapters"][0]["duration_ms"] > 0
    assert api.ctx.speech.tts.sample_rate == 22050


def test_tts42_missing_language_and_no_voice(api, hub):  # noqa: F811
    hub.install(AMY)  # English only
    assert api.put(f"{V1}/settings/tts", json={"backend": "piper"}).status_code == 200
    draft_id = _upload(api, "zh.txt", ("第一章\n\n" + "这是一个很长的中文句子，用来测试语言检测。" * 30).encode())
    _wait(api, draft_id, "review")
    r = api.post(f"{V1}/drafts/{draft_id}/approve", json={})
    assert r.status_code == 400 and "Piper can't read" in r.json()["detail"]  # never read by an English voice
    # Its last voice deleted while Piper is the engine: books still clean, converting asks for a voice
    assert api.delete(f"{ASSETS}/{AMY}").status_code == 200
    info = api.get(f"{V1}/info").json()
    assert info["languages"] == [] and info["voices"] == []
    draft_id = _upload(api, "story.txt", STORY.encode())
    _wait(api, draft_id, "review")
    r = api.post(f"{V1}/drafts/{draft_id}/approve", json={})
    assert r.status_code == 400 and r.json()["detail"] == piper.NO_VOICES
    r = api.post(f"{V1}/drafts", files={"file": ("s.txt", STORY.encode())}, data={"auto": "true"})
    assert r.status_code == 400 and r.json()["detail"] == piper.NO_VOICES  # clean & convert needs a voice
