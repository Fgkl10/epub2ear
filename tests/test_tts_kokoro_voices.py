"""Which Kokoro voices the voice lists offer, picked in Settings (D-051)."""
from desktop.server import service
from desktop.tts import build, kokoro, models
from desktop.tts.kokoro import SHOWN_BY_DEFAULT, V10_VOICES, KokoroBackend
from tests.test_server import V1, STORY, _upload, _wait, api  # noqa: F401


def test_tts43_catalog_and_defaults(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "ROOT", tmp_path)
    assert len(V10_VOICES["en"]) == 28 and len(V10_VOICES["zh"]) == 8
    every = [v for ids in V10_VOICES.values() for v in ids]
    assert len(set(every)) == len(every)
    assert all(set(SHOWN_BY_DEFAULT[lang]) <= set(V10_VOICES[lang]) for lang in V10_VOICES)
    k = KokoroBackend()
    # nothing saved: the 14 English and 8 Chinese voices offered before D-051
    assert k.voice_ids("en") == SHOWN_BY_DEFAULT["en"] and k.voice_ids("zh") == V10_VOICES["zh"]
    assert "am_echo" not in k.voice_ids() and "am_echo" in k.all_voice_ids()
    assert k.voice("am_echo") is None and k.voice_language("am_echo") == "en"
    # a saved choice; a language left empty by hand gets its defaults back
    kokoro.save_shown_v10({"am_echo", "bf_lily"})
    assert k.voice_ids("en") == ["am_echo", "bf_lily"] and k.voice_ids("zh") == V10_VOICES["zh"]
    assert k.default_voice("en") == "am_echo"  # af_heart isn't offered: the first one that is


ASSETS = f"{V1}/engines/kokoro/assets"


def _voices(body):
    """The toggle group of an /engines/kokoro/assets answer."""
    group = next(g for g in body["groups"] if g["id"] == "voices")
    assert group["kind"] == "toggle"
    return group


def test_tts44_tick_and_untick_on_the_page(api, _keep_kokoro_voice_files):  # noqa: F811
    group = _voices(api.get(ASSETS).json())
    assert group["status_key"] is None and len(group["assets"]) == 36
    echo = next(v for v in group["assets"] if v["id"] == "am_echo")
    assert echo["language"] == "en" and echo["installed"] is False and echo["hearable"]
    assert echo["voice"] == {**echo["voice"], "gender": "male", "accent": "us", "name": "Echo"}
    assert echo["voice"]["traits"] is not None
    r = api.post(f"{ASSETS}/am_echo")
    assert r.status_code == 200 and next(v for v in _voices(r.json())["assets"] if v["id"] == "am_echo")["installed"]
    en = api.get(f"{V1}/info").json()["languages"][0]
    assert "am_echo" in en["voices"] and "Echo" in [d["name"] for d in en["voice_details"]]
    assert api.delete(f"{ASSETS}/af_heart").status_code == 200
    info = api.get(f"{V1}/info").json()
    assert "af_heart" not in info["voices"] and info["default_voice"] == "af_bella"
    assert _keep_kokoro_voice_files == ["af_heart"]  # its cached file goes (conftest keeps the real one)
    assert api.get(f"{V1}/voices/af_heart/sample").status_code == 200  # still heard before ticking it again
    assert api.post(f"{ASSETS}/zz_nobody").status_code == 404
    assert api.delete(f"{ASSETS}/zz_nobody").status_code == 404


def test_tts45_last_voice_and_voice_in_use(api):  # noqa: F811
    for v in V10_VOICES["zh"][1:]:
        assert api.delete(f"{ASSETS}/{v}").status_code == 200
    r = api.delete(f"{ASSETS}/{V10_VOICES['zh'][0]}")
    assert r.status_code == 400 and "at least one" in r.json()["detail"]
    service.jobs.jobs["x"] = {"status": "running", "voice": "bm_george"}
    r = api.delete(f"{ASSETS}/bm_george")
    assert r.status_code == 409
    del service.jobs.jobs["x"]
    assert api.delete(f"{ASSETS}/bm_george").status_code == 200
    # a voice no longer offered can't be picked for a book
    draft_id = _upload(api, "story.txt", STORY.encode())
    _wait(api, draft_id, "review")
    r = api.post(f"{V1}/drafts/{draft_id}/approve", json={"voice": "bm_george"})
    assert r.status_code == 400 and "Unknown voice" in r.json()["detail"]


def test_tts46_v11_zh_lists_english_only(api, monkeypatch):  # noqa: F811
    monkeypatch.setattr(kokoro, "zh_installed", lambda: True)
    monkeypatch.setattr(models, "zh_installed", lambda: True)
    group = _voices(api.get(ASSETS).json())
    assert group["status_key"] == "engine.kokoro.voices.v11_zh"
    assert {v["language"] for v in group["assets"]} == {"en"}
    # a hidden Chinese v1.0 voice can still be unticked, but not while a conversion reads with it
    service.jobs.jobs["x"] = {"status": "running", "voice": "zf_xiaoxiao"}
    assert api.delete(f"{ASSETS}/zf_xiaoxiao").status_code == 409
    del service.jobs.jobs["x"]
    assert api.delete(f"{ASSETS}/zf_xiaoxiao").status_code == 200
