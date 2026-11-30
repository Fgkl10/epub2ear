"""The Azure AI Speech backend (D-048), offline: urlopen is replaced by a fake Azure."""
import io
import json
import urllib.error

import numpy as np
import pytest

from desktop.paths import DataPaths
from desktop.tts import azure, backend, build
from tests.test_api import _approve
from tests.test_server import STORY, V1, _upload, _wait, api  # noqa: F401 - api is a fixture

KEY = "test-key-not-real"

VOICE_LIST = [
    {"ShortName": "en-US-AvaNeural", "DisplayName": "Ava", "Gender": "Female", "Locale": "en-US", "VoiceType": "Neural"},
    {"ShortName": "en-US-AndrewNeural", "DisplayName": "Andrew", "Gender": "Male", "Locale": "en-US",
     "VoiceType": "Neural"},
    {"ShortName": "en-GB-SoniaNeural", "DisplayName": "Sonia", "Gender": "Female", "Locale": "en-GB",
     "VoiceType": "Neural"},
    {"ShortName": "en-AU-NatashaNeural", "DisplayName": "Natasha", "Gender": "Female", "Locale": "en-AU",
     "VoiceType": "Neural"},
    {"ShortName": "zh-CN-XiaoxiaoNeural", "DisplayName": "Xiaoxiao", "Gender": "Female", "Locale": "zh-CN",
     "VoiceType": "Neural"},
    {"ShortName": "zh-TW-HsiaoChenNeural", "DisplayName": "HsiaoChen", "Gender": "Female", "Locale": "zh-TW",
     "VoiceType": "Neural"},
    {"ShortName": "zh-HK-HiuMaanNeural", "DisplayName": "HiuMaan", "Gender": "Female", "Locale": "zh-HK",
     "VoiceType": "Neural"},
    {"ShortName": "zh-CN-sichuan-YunxiNeural", "DisplayName": "Yunxi Sichuan", "Gender": "Male",
     "Locale": "zh-CN-sichuan", "VoiceType": "Neural"},
    {"ShortName": "en-US-Ava:DragonHDLatestNeural", "DisplayName": "Ava HD", "Gender": "Female", "Locale": "en-US",
     "VoiceType": "Neural"},
    {"ShortName": "en-US-OldStandard", "DisplayName": "Old", "Gender": "Female", "Locale": "en-US",
     "VoiceType": "Standard"},
]


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class FakeAzure:
    """Answers the two routes. `fail` is a list of HTTP codes to answer with first, one per call."""

    def __init__(self):
        self.calls = []
        self.fail: list[int] = []

    def __call__(self, req, timeout=None):
        self.calls.append(req)
        if self.fail:
            code = self.fail.pop(0)
            raise urllib.error.HTTPError(req.full_url, code, "no", {"Retry-After": "0"}, io.BytesIO(b""))
        if req.full_url.endswith("/cognitiveservices/voices/list"):
            return _Resp(json.dumps(VOICE_LIST).encode())
        assert req.full_url.endswith("/cognitiveservices/v1")
        n = 2400 + len(req.data)  # 0.1 s plus a little per byte of SSML
        return _Resp((np.full(n, 16384, dtype="<i2")).tobytes())


@pytest.fixture
def fake(monkeypatch, tmp_path):
    f = FakeAzure()
    monkeypatch.setattr(azure, "_urlopen", f)
    monkeypatch.setattr(azure, "_sleep", lambda s: None)
    monkeypatch.setenv("AZURE_SPEECH_KEY", KEY)
    monkeypatch.setenv("AZURE_SPEECH_REGION", "WestEurope")
    monkeypatch.delenv(backend.ENV, raising=False)
    return f


def test_tts23_voice_list_filtered_and_cached(fake, tmp_path):
    b = azure.AzureBackend(DataPaths(tmp_path))
    assert b.voice_ids() == ["en-US-AvaNeural", "en-US-AndrewNeural", "en-GB-SoniaNeural",
                             "zh-CN-XiaoxiaoNeural", "zh-TW-HsiaoChenNeural"]
    assert b.languages() == ["en", "zh"]
    assert b.voice("en-GB-SoniaNeural").public() == {"id": "en-GB-SoniaNeural", "gender": "female", "accent": "gb",
                                                       "name": "Sonia", "number": None, "traits": []}
    assert b.voice("zh-TW-HsiaoChenNeural").accent is None
    assert b.default_voice("en") == "en-US-AvaNeural" and b.default_voice("zh") == "zh-CN-XiaoxiaoNeural"
    assert b.voice_for("en-US-AvaNeural", "zh") == "zh-CN-XiaoxiaoNeural"
    assert (tmp_path / "cache" / "azure-voices-westeurope.json").exists()
    assert fake.calls[0].full_url == "https://westeurope.tts.speech.microsoft.com/cognitiveservices/voices/list"
    again = azure.AzureBackend(DataPaths(tmp_path))  # a later start: read from the saved file
    assert again.voice_ids() == b.voice_ids() and len(fake.calls) == 1


def test_tts24_synth_request(fake, tmp_path):
    b = azure.AzureBackend(DataPaths(tmp_path))
    audio = b.synth('Tom & "Jerry" <run>', "en-GB-SoniaNeural", 1.5)
    req = fake.calls[-1]
    body = req.data.decode()
    assert 'xml:lang="en-GB"' in body and 'name="en-GB-SoniaNeural"' in body and 'rate="+50%"' in body
    assert "Tom &amp; \"Jerry\" &lt;run&gt;" in body
    assert req.get_header("X-microsoft-outputformat") == "raw-24khz-16bit-mono-pcm"
    assert req.get_header("Content-type") == "application/ssml+xml"
    assert req.get_header("Ocp-apim-subscription-key") == KEY and KEY not in req.full_url
    assert audio.dtype == np.float32 and len(audio) == 2400 + len(req.data) and audio[0] == pytest.approx(0.5)
    assert 'rate="-20%"' in azure.ssml("x", "en-US-AvaNeural", 0.8)
    assert len(b.synth("   ", "en-US-AvaNeural")) == 0 and fake.calls[-1] is req  # nothing sent


def test_tts25_retries_and_rejected_key(fake, tmp_path):
    b = azure.AzureBackend(DataPaths(tmp_path))
    fake.fail = [429, 503]
    assert len(b.synth("Hello.", "en-US-AvaNeural")) > 0 and len(fake.calls) == 3
    fake.fail = [429] * azure.TRIES
    with pytest.raises(azure.AzureError, match="after 5 tries"):
        b.synth("Hello.", "en-US-AvaNeural")
    fake.fail, n = [401], len(fake.calls)
    with pytest.raises(azure.AzureError, match="rejected the key for region westeurope"):
        b.synth("Hello.", "en-US-AvaNeural")
    assert len(fake.calls) == n + 1  # no retry


def test_tts26_not_set_up(tmp_path, monkeypatch):
    monkeypatch.delenv("AZURE_SPEECH_KEY", raising=False)
    monkeypatch.delenv(backend.ENV, raising=False)
    assert backend.unavailable("azure") == azure.NOT_SET_UP and backend.unavailable("kokoro") is None
    with pytest.raises(ValueError, match="AZURE_SPEECH_KEY"):
        backend.chosen(tmp_path, "azure")
    backend.save_setting(tmp_path, "tts", "azure")  # picked once, the key is gone since: back to Kokoro
    assert backend.chosen(tmp_path) == ("kokoro", None)


def test_tts27_switch_not_set_up_on_the_page(api, monkeypatch):  # noqa: F811
    monkeypatch.delenv("AZURE_SPEECH_KEY", raising=False)
    s = api.get(f"{V1}/settings/tts").json()
    az = next(b for b in s["backends"] if b["id"] == "azure")
    assert az["available"] is False and "AZURE_SPEECH_KEY" in az["reason"]
    r = api.put(f"{V1}/settings/tts", json={"backend": "azure"})
    assert r.status_code == 400 and "AZURE_SPEECH_KEY" in r.json()["detail"]
    assert backend.read_settings(api.ctx.paths.root) == {}


def test_tts28_wrong_key_refused_at_switch(api, fake):  # noqa: F811
    fake.fail = [401]
    r = api.put(f"{V1}/settings/tts", json={"backend": "azure"})
    assert r.status_code == 400 and "rejected the key" in r.json()["detail"]
    assert api.ctx.speech.tts.id != "azure"


def test_tts29_convert_with_azure(api, fake):  # noqa: F811
    r = api.put(f"{V1}/settings/tts", json={"backend": "azure"})
    assert r.status_code == 200 and r.json()["backend"] == "azure"
    info = api.get(f"{V1}/info").json()
    assert info["default_voice"] == "en-US-AvaNeural"
    assert [lang["code"] for lang in info["languages"]] == ["en", "zh"]
    draft_id = _upload(api, "story.txt", STORY.encode())
    _wait(api, draft_id, "review")
    d = _approve(api, draft_id, voice="en-GB-SoniaNeural")
    book = api.get(f"{V1}/books/{d['book_id']}").json()
    assert book["voice"] == "en-GB-SoniaNeural" and book["chapters"][0]["duration_ms"] > 0
    synths = [c for c in fake.calls if c.full_url.endswith("/v1")]
    assert synths and all(b'name="en-GB-SoniaNeural"' in c.data for c in synths)
    # A resumed run (D-038) takes the sentences made so far from the cache: nothing is sent, or billed, twice.
    first = build.CachedSynth(api.ctx.speech.tts, "en-US-AvaNeural", 1.0, api.ctx.paths.cache / "resume")
    first("One sentence.")
    n = len(fake.calls)
    build.CachedSynth(api.ctx.speech.tts, "en-US-AvaNeural", 1.0, api.ctx.paths.cache / "resume")("One sentence.")
    assert len(fake.calls) == n
    assert api.ctx.speech.tts.cache_key("en-US-AvaNeural", 1.0, "x") == "azure|en-US-AvaNeural|1.0|x"


def test_tts30_info_when_voice_list_fails(api, fake, monkeypatch):  # noqa: F811
    assert api.put(f"{V1}/settings/tts", json={"backend": "azure"}).status_code == 200
    api.ctx.speech.tts.unload()
    (api.ctx.paths.cache / "azure-voices-westeurope.json").unlink()
    fake.fail = [500] * azure.TRIES
    r = api.get(f"{V1}/info")
    assert r.status_code == 503 and "failed after" in r.json()["detail"]
    fake.fail = [500] * azure.TRIES
    assert api.get(f"{V1}/voices/en-US-AvaNeural/sample").status_code == 503


def test_tts31_voice_sample_and_failed_synth(api, fake):  # noqa: F811
    assert api.put(f"{V1}/settings/tts", json={"backend": "azure"}).status_code == 200
    fake.fail = [500] * azure.TRIES
    assert api.get(f"{V1}/voices/en-GB-SoniaNeural/sample").status_code == 503  # Azure down: no crash, no file
    r = api.get(f"{V1}/voices/en-GB-SoniaNeural/sample")
    assert r.status_code == 200 and list(api.ctx.paths.samples.glob("azure-en-GB-SoniaNeural-*.m4a"))
