"""The Azure AI Speech backend (D-048): Microsoft's cloud neural voices over the REST API.

Book text is sent to Azure and billed per character, so this is opt-in: it works only when AZURE_SPEECH_KEY and
AZURE_SPEECH_REGION are set in the server's environment. The key is never written to a file or sent through this
app's HTTP API. Only the standard library is used (no Speech SDK).
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

import numpy as np

from .backend import Backend, EngineInfo, Voice

KEY_ENV = "AZURE_SPEECH_KEY"
REGION_ENV = "AZURE_SPEECH_REGION"
SAMPLE_RATE = 24000
OUTPUT_FORMAT = "raw-24khz-16bit-mono-pcm"
USER_AGENT = "ebook-audio"
TIMEOUT_S = 30
TRIES = 5
LIST_MAX_AGE_S = 7 * 24 * 3600

# The locales the app reads, and the accent the clients show for them (web voiceLabel, Android ConvertRules).
LOCALES = {"en-US": ("en", "us"), "en-GB": ("en", "gb"), "zh-CN": ("zh", None), "zh-TW": ("zh", None)}
DEFAULT_VOICES = {"en": "en-US-AvaNeural", "zh": "zh-CN-XiaoxiaoNeural"}
_SAFE_ID = re.compile(r"[A-Za-z0-9-]+")  # voice ids end up in sample file names and URLs
NOT_SET_UP = f"Azure AI Speech is not set up: set {KEY_ENV} and {REGION_ENV} before starting the server"


class AzureError(RuntimeError):
    pass


def key_and_region() -> tuple[str, str] | None:
    key, region = os.environ.get(KEY_ENV, "").strip(), os.environ.get(REGION_ENV, "").strip().lower()
    return (key, region) if key and region else None


def unavailable() -> str | None:
    """None when the backend can be used, else why not."""
    return None if key_and_region() else NOT_SET_UP


def _host(region: str) -> str:
    return f"https://{region}.tts.speech.microsoft.com"


def voices_from_list(raw: list[dict]) -> list[Voice]:
    """Azure's voice list -> the voices the app offers: neural voices of LOCALES, in Azure's order."""
    out = []
    for v in raw:
        locale, short = v.get("Locale"), v.get("ShortName")
        if locale not in LOCALES or not short or v.get("VoiceType", "Neural") != "Neural":
            continue
        if not _SAFE_ID.fullmatch(short):  # HD voices ("en-US-Ava:DragonHDLatestNeural"): ':' can't be in a file name
            continue
        gender = str(v.get("Gender", "")).lower()
        if gender not in ("female", "male"):
            continue
        lang, accent = LOCALES[locale]
        out.append(Voice(id=short, language=lang, gender=gender, accent=accent,
                         name=v.get("DisplayName") or short.split("-")[-1].removesuffix("Neural")))
    return out


def ssml(text: str, voice: str, speed: float) -> str:
    locale = "-".join(voice.split("-")[:2])
    rate = f"{round((speed - 1) * 100):+d}%"
    return (f"<speak version=\"1.0\" xmlns=\"http://www.w3.org/2001/10/synthesis\" xml:lang={quoteattr(locale)}>"
            f"<voice name={quoteattr(voice)}><prosody rate={quoteattr(rate)}>{escape(text)}</prosody></voice></speak>")


def pcm_to_float(data: bytes) -> np.ndarray:
    data = data[: len(data) // 2 * 2]
    return np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768.0


class AzureBackend(Backend):
    """Stateless HTTP calls, so synth() needs no lock. The voice list is fetched once and kept in
    <data>/cache/azure-voices-<region>.json for a week (and used when a refetch fails)."""

    id = "azure"
    name = "Azure AI Speech"
    sample_rate = SAMPLE_RATE

    def __init__(self, cache_dir: Path | None = None):
        self._cache_dir = cache_dir
        self._voices: list[Voice] | None = None
        self._lock = threading.Lock()

    # ---- config

    def _config(self) -> tuple[str, str]:
        kr = key_and_region()
        if kr is None:
            raise AzureError(NOT_SET_UP)
        return kr

    def _cache_file(self, region: str) -> Path:
        if self._cache_dir is None:
            from . import build  # at call time: the data folder can be set after import (tests, EBOOK_AUDIO_DATA)

            return build.ROOT / "cache" / f"azure-voices-{region}.json"
        return self._cache_dir / f"azure-voices-{region}.json"

    # ---- HTTP

    def _request(self, method: str, path: str, body: bytes | None = None, headers: dict | None = None) -> bytes:
        """One call with retries on 429 and 5xx (Retry-After, else 1, 2, 4… s). A rejected key fails at once."""
        key, region = self._config()
        req_headers = {"Ocp-Apim-Subscription-Key": key, "User-Agent": USER_AGENT, **(headers or {})}
        last = ""
        for attempt in range(TRIES):
            req = urllib.request.Request(_host(region) + path, data=body, headers=req_headers, method=method)
            try:
                with _urlopen(req, timeout=TIMEOUT_S) as r:
                    return r.read()
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    raise AzureError(f"Azure rejected the key for region {region} (HTTP {e.code})") from None
                if e.code != 429 and e.code < 500:
                    detail = e.read()[:300].decode("utf-8", "replace").strip()
                    raise AzureError(f"Azure speech request failed (HTTP {e.code}){': ' + detail if detail else ''}") \
                        from None
                last = f"HTTP {e.code}"
                wait = _retry_after(e.headers.get("Retry-After") if e.headers else None, attempt)
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last = str(getattr(e, "reason", e))
                wait = 2 ** attempt
            if attempt < TRIES - 1:
                _sleep(wait)
        raise AzureError(f"Azure speech request failed after {TRIES} tries ({last})")

    # ---- voices

    def voices(self, lang: str | None = None) -> list[Voice]:
        return [v for v in self._all_voices() if lang in (None, v.language)]

    def _all_voices(self) -> list[Voice]:
        with self._lock:
            if self._voices is None:
                self._voices = voices_from_list(self._voice_list())
            return self._voices

    def _voice_list(self) -> list[dict]:
        _, region = self._config()
        path = self._cache_file(region)
        saved = None
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            if time.time() - path.stat().st_mtime < LIST_MAX_AGE_S:
                return saved
        except (OSError, ValueError):
            pass
        try:
            raw = json.loads(self._request("GET", "/cognitiveservices/voices/list"))
        except (AzureError, ValueError):
            if saved is not None:
                return saved  # offline or throttled: last week's list is fine
            raise
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(raw), encoding="utf-8")
        os.replace(tmp, path)
        return raw

    def languages(self) -> list[str]:  # what its locales speak; known without the voice list
        return list(dict.fromkeys(lang for lang, _ in LOCALES.values()))

    def default_voice(self, lang: str) -> str:
        ids = self.voices(lang)
        want = DEFAULT_VOICES.get(lang)
        if any(v.id == want for v in ids):
            return want
        female = [v.id for v in ids if v.gender == "female"]
        if female or ids:
            return (female or [v.id for v in ids])[0]
        raise AzureError(f"Azure offers no voice for {lang}")

    def voice_language(self, voice_id: str) -> str | None:  # without the list, like Kokoro's
        entry = LOCALES.get("-".join(voice_id.split("-")[:2]))
        return entry[0] if entry else None

    def unload(self) -> None:
        with self._lock:
            self._voices = None

    # ---- speech

    def synth(self, text: str, voice: str, speed: float = 1.0) -> np.ndarray:
        if not text.strip():
            return np.zeros(0, dtype=np.float32)
        data = self._request("POST", "/cognitiveservices/v1", ssml(text, voice, speed).encode("utf-8"),
                             {"Content-Type": "application/ssml+xml", "X-Microsoft-OutputFormat": OUTPUT_FORMAT})
        return pcm_to_float(data)


_sleep = time.sleep  # the tests replace these two
_urlopen = urllib.request.urlopen


def _retry_after(value: str | None, attempt: int) -> float:
    try:
        return min(max(float(value), 0.0), 60.0)
    except (TypeError, ValueError):
        return float(2 ** attempt)


ENGINE = EngineInfo("azure", "Azure AI Speech", AzureBackend, order=10, unavailable=unavailable,
                    note_key="engine.azure.note")
