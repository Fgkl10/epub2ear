"""The Piper backend (D-050): https://github.com/OHF-Voice/piper1-gpl, local, on the CPU (onnxruntime).

An optional install (requirements-piper.txt; Piper is GPL-3.0, this project MIT): nothing here imports piper until
the first sentence. Its voices are the catalog voices the user downloaded in Settings plus their own voice files
(tts/piper_voices.py). Each voice is a small model of its own, loaded on first use and kept until unload().
"""
from __future__ import annotations

import importlib.util
import threading

import numpy as np

from ..core.assets import Asset, AssetBusy, AssetGroup, AssetNotFound, AssetRefused, Fact, Voice
from ..paths import DataPaths
from . import piper_voices
from .backend import Backend, EngineInfo

SAMPLE_RATE = 22050  # every catalog voice's; a voice at another rate (an own low-quality one) is resampled to it
ENGINE_MODULE = "piper"  # the module engine_installed() looks for (tests point it elsewhere)

NOT_INSTALLED = "Piper isn't installed: pip install -r requirements-piper.txt, then restart the server"
NO_VOICES = "No Piper voice yet: download one under Piper voices in Settings"  # refuses converting, not picking


def engine_installed() -> bool:
    return importlib.util.find_spec(ENGINE_MODULE) is not None


def _voices() -> list[Voice]:
    """The installed voices: downloaded catalog voices in catalog order, then the own voices. An own voice has no
    gender (""), so the clients show only its id (api._voices leaves it out of voice_details)."""
    found = [Voice(id=v.id, language=v.language, gender=v.gender, accent=v.accent, name=v.name)
             for v in piper_voices.CATALOG if piper_voices.installed_paths(v.id)]
    found += [Voice(id=o.id, language=o.language, gender="", accent=o.accent, name=o.id)
              for o in piper_voices.own_voices()]
    return found


def unavailable() -> str | None:
    """Only a missing install stops Piper from being picked. With no voice yet it can be picked, so its Settings
    box (shown only with Piper) offers the downloads; converting is refused until a voice is there."""
    return None if engine_installed() else NOT_INSTALLED


def _files(voice_id: str):
    paths = piper_voices.installed_paths(voice_id)
    if paths:
        return paths
    own = next((o for o in piper_voices.own_voices() if o.id == voice_id), None)
    if own is None:
        raise RuntimeError(f"The Piper voice {voice_id} isn't installed")
    return own.model, own.config


def resample(audio: np.ndarray, rate: int, to: int = SAMPLE_RATE) -> np.ndarray:
    """Linear interpolation: enough for the one case, an own 16 kHz "low" voice raised to 22.05 kHz (numpy only;
    the catalog voices are all 22050 Hz already)."""
    if rate == to or len(audio) == 0:
        return audio
    n = round(len(audio) * to / rate)
    return np.interp(np.arange(n) * (rate / to), np.arange(len(audio)), audio).astype(np.float32)


class PiperBackend(Backend):
    id = "piper"
    name = "Piper"
    sample_rate = SAMPLE_RATE

    def __init__(self, paths: DataPaths) -> None:
        super().__init__(paths)
        self._lock = threading.Lock()  # espeak-ng and the phonemizers are not thread-safe
        self._loaded: dict = {}  # voice id -> PiperVoice

    def voices(self, lang: str | None = None) -> list[Voice]:
        return [v for v in _voices() if lang is None or v.language == lang]

    def languages(self) -> list[str]:
        langs = {v.language for v in _voices()}
        return [lang for lang in ("en", "zh") if lang in langs]

    def default_voice(self, lang: str) -> str:
        ids = self.voice_ids(lang)
        preferred = piper_voices.PREFERRED.get(lang)
        if preferred in ids:
            return preferred
        if ids:
            return ids[0]
        any_voice = self.voice_ids()  # no voice of that language: the caller refuses the book (D-045)
        return any_voice[0] if any_voice else ""

    def _voice(self, voice_id: str):
        v = self._loaded.get(voice_id)
        if v is None:
            from piper import PiperVoice

            model, config = _files(voice_id)
            piper_voices.OWN_DIR.mkdir(parents=True, exist_ok=True)
            # download_dir: where Piper puts the g2pW model its pinyin voices need (inside the project, D-028)
            v = PiperVoice.load(model, config_path=config, use_cuda=False, download_dir=piper_voices.OWN_DIR)
            self._loaded[voice_id] = v
        return v

    def synth(self, text: str, voice: str, speed: float = 1.0) -> np.ndarray:
        """Mono float32 audio at 22050 Hz for one sentence."""
        if not text.strip():
            return np.zeros(0, dtype=np.float32)
        from piper import SynthesisConfig

        with self._lock:
            v = self._voice(voice)
            known = piper_voices.BY_ID.get(voice)
            if (known.language if known else self.voice_language(voice)) == "zh":
                from .kokoro import to_simplified  # pronunciation only, as for Kokoro (D-043)

                text = to_simplified(text)
            # length_scale < 1 is faster; the voice's own setting is the 1.0x pace. No per-sentence peak
            # normalization: it makes every sentence hit 0 dB (about 10 dB louder than Kokoro) and evens out
            # nothing between sentences; the raw level is about Kokoro's (D-050).
            cfg = SynthesisConfig(length_scale=v.config.length_scale / max(speed, 0.1), normalize_audio=False)
            chunks = [c.audio_float_array for c in v.synthesize(text, cfg)]
            rate = v.config.sample_rate
        audio = np.concatenate(chunks).astype(np.float32) if chunks else np.zeros(0, dtype=np.float32)
        return resample(audio, rate)

    def unload(self, voice_id: str | None = None) -> None:
        """Free every loaded voice, or one (it was deleted)."""
        with self._lock:
            if voice_id is None:
                self._loaded.clear()
            else:
                self._loaded.pop(voice_id, None)

    def no_voices_message(self) -> str:
        return NO_VOICES

    # ---- assets (D-052): the catalog voices to download or delete, and the user's own voice files

    def asset_groups(self) -> list[AssetGroup]:
        if not engine_installed():
            return []
        rows = []
        for r in voices.status():
            voice = None if r["own"] else Voice(id=r["id"], language=r["language"], gender=r["gender"],
                                                 accent=r["accent"], name=r["name"])
            mb = Fact(key="assets.size", params={"mb": round(r["size_bytes"] / 1e6)})
            facts = (mb,) if r["own"] else (Fact(text=r["quality"]), mb,
                                            Fact(key="engine.piper.license", params={"license": r["license"]}))
            rows.append(Asset(id=r["id"], language=r["language"], voice=voice,
                              label_key="engine.piper.own" if r["own"] else None,
                              label_params={"id": r["id"]} if r["own"] else {}, facts=facts,
                              size_bytes=r["size_bytes"], link=r["card_url"],
                              link_key="engine.piper.card" if r["card_url"] else None, installed=r["installed"],
                              installing=r["installing"], done_bytes=r["done_bytes"], total_bytes=r["size_bytes"],
                              error=r["error"], deletable=not r["own"], voices=(r["id"],)))
        return [AssetGroup(id="voices", kind="download", title_key="engine.piper.title",
                           about_key="engine.piper.about", assets=tuple(rows),
                           status_key=None if any(a.installed for a in rows) else "engine.piper.none",
                           confirm_delete_key="engine.piper.confirm_delete")]

    def install_asset(self, asset_id: str) -> None:
        """Start downloading a catalog voice; refused without the Piper engine, or while another voice downloads."""
        if not engine_installed():
            raise AssetRefused(NOT_INSTALLED)
        try:
            voices.install(asset_id)
        except KeyError:
            raise AssetNotFound(asset_id) from None
        except RuntimeError as e:
            raise AssetBusy(str(e)) from None

    def delete_asset(self, asset_id: str) -> None:
        """Delete a downloaded catalog voice. An own voice is the user's file and stays (they delete it from
        models/piper/)."""
        if any(o.id == asset_id for o in piper_voices.own_voices()):
            raise AssetRefused("This is your own voice file: delete it from models/piper/ yourself")
        try:
            voices.remove(asset_id)
        except KeyError:
            raise AssetNotFound(asset_id) from None
        except RuntimeError as e:
            raise AssetBusy(str(e)) from None
        self.unload(asset_id)


voices = piper_voices.PiperVoices()  # one download at a time, for every PiperBackend
ENGINE = EngineInfo("piper", "Piper", PiperBackend, order=20, unavailable=unavailable)
