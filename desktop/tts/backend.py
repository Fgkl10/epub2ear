"""The TTS backend interface (D-045): text + voice -> audio, the voices on offer, the languages they speak.

The backends are Kokoro (kokoro.py, local), Azure AI Speech (azure.py, cloud, D-048) and Piper (piper.py, local,
optional install, D-050). The rest of the app goes through this interface only (D-052): each engine module in this
package sets a module-level ENGINE, and engines() finds them, so another engine is one more file here. What an engine
lets the user download, delete or tick in Settings (models, voices) is its "assets", served generically.
Nothing heavy is imported here or by an engine module at load: listing voices never loads a model (CI has no torch),
and a backend loads its model on the first synth().
"""
from __future__ import annotations

import importlib
import json
import os
import pkgutil
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .. import ENV_PREFIX, env
from ..core.assets import AssetGroup, AssetNotFound, Voice
from ..paths import DataPaths

DEFAULT_BACKEND = "kokoro"
SETTINGS_FILE = "settings.json"  # in the data folder, next to library/ (written by the server's page)
ENV = ENV_PREFIX + "TTS"  # the old EBOOK_AUDIO_TTS is read too (desktop.env)


class Backend:
    """A speech engine. Subclasses set `id`, `name`, `sample_rate` and implement the four methods marked below.
    synth() is called from the conversion worker and from voice samples at the same time, so it must be safe to call
    from two threads (Kokoro takes a lock). `paths` is the data folder, for an engine's settings and caches."""

    id = ""
    name = ""
    sample_rate = 24000

    def __init__(self, paths: DataPaths) -> None:
        self.paths = paths

    def languages(self) -> list[str]:  # implement: the languages its voices speak (a subset of core's)
        raise NotImplementedError

    def voices(self, lang: str | None = None) -> list[Voice]:  # implement: every voice, or one language's
        raise NotImplementedError

    def default_voice(self, lang: str) -> str:  # implement
        raise NotImplementedError

    def synth(self, text: str, voice: str, speed: float = 1.0) -> np.ndarray:  # implement
        """Mono float32 audio at `sample_rate` for one sentence."""
        raise NotImplementedError

    def unload(self) -> None:
        """Free the model (another backend was picked). The next synth() loads it again."""

    def cache_key(self, voice: str, speed: float, text: str) -> str:
        """The text the sentence cache is keyed on (sha1 of it). Includes the backend, so two engines never share
        audio; Kokoro keeps its key from before backends existed, so old caches stay valid."""
        return f"{self.id}|{voice}|{speed}|{text}"

    def sample_name(self, voice: str, digest: str) -> str:
        """The file a voice sample is kept in (cache/voice-samples/)."""
        return f"{self.id}-{voice}-{digest}.m4a"

    def no_voices_message(self) -> str:
        """Why a book can't be converted while the engine has no voice (Piper before a download, D-050)."""
        return f"{self.name} has no voices"

    # ---- optional: assets the user manages in Settings (D-052). The state lives in the engine's module, not in the
    # instance: the server lists and changes the assets of an engine that isn't the one in use too.

    def asset_groups(self) -> list[AssetGroup]:
        return []

    def install_asset(self, asset_id: str) -> None:
        """Start installing (a download runs in a background thread: poll asset_groups()) or tick. Raises
        AssetNotFound, AssetRefused or AssetBusy."""
        raise AssetNotFound(asset_id)

    def delete_asset(self, asset_id: str) -> None:
        """Delete or untick, and free what this instance has loaded of it. The server has already refused it while a
        conversion uses one of the asset's voices. Raises AssetNotFound, AssetRefused or AssetBusy."""
        raise AssetNotFound(asset_id)

    # ---- shared helpers, built on the methods above

    def voice_ids(self, lang: str | None = None) -> list[str]:
        return [v.id for v in self.voices(lang)]

    def all_voice_ids(self) -> list[str]:
        """Voices a sample can be made of: the offered ones, plus (Kokoro, D-051) those not ticked in Settings."""
        return self.voice_ids()

    def voice(self, voice_id: str) -> Voice | None:
        return next((v for v in self.voices() if v.id == voice_id), None)

    def voice_language(self, voice_id: str) -> str | None:
        v = self.voice(voice_id)
        return v.language if v else None

    def voice_for(self, voice_id: str, lang: str) -> str:
        """The voice to read a book in `lang` with: the chosen one when it speaks that language, else the language's
        default (an English voice was picked at upload and the book turned out Chinese, D-043)."""
        return voice_id if self.voice_language(voice_id) == lang else self.default_voice(lang)


# ---------------------------------------------------------------- the engines (D-052)

@dataclass(frozen=True)
class EngineInfo:
    """What an engine module tells the app, as its module-level ENGINE. Creating a backend is cheap: its model loads
    on the first synth(). `unavailable`: why it can't be used now (Azure without its key), None when it can; it must
    not import the engine's packages. `note_key`: an i18n key the page shows under the engine dropdown while the
    engine is picked or not set up (Azure's privacy and cost note)."""

    id: str
    name: str  # shown in the page's dropdown
    factory: Callable[[DataPaths], Backend]
    order: int = 100  # place in the dropdown
    unavailable: Callable[[], str | None] | None = None
    note_key: str | None = None


_engines: dict[str, EngineInfo] | None = None
_engines_lock = threading.Lock()


def engines() -> dict[str, EngineInfo]:
    """id -> EngineInfo for every module of this package that sets ENGINE, in `order`. Found once, on first use (the
    engine modules import this one). Tests add a fake engine with monkeypatch.setitem(engines(), ...)."""
    global _engines
    with _engines_lock:
        if _engines is None:
            found = []
            for m in pkgutil.iter_modules([str(Path(__file__).parent)]):
                info = getattr(importlib.import_module(f"{__package__}.{m.name}"), "ENGINE", None)
                if isinstance(info, EngineInfo):
                    found.append(info)
            _engines = {e.id: e for e in sorted(found, key=lambda e: (e.order, e.id))}
        return _engines


def unavailable(name: str) -> str | None:
    info = engines().get(name)
    return info.unavailable() if info and info.unavailable else None


def check_name(name: str) -> None:
    if name not in engines():
        raise ValueError(f"Unknown TTS backend {name!r}: choose one of {', '.join(engines())}")


def create(name: str, paths: DataPaths) -> Backend:
    check_name(name)
    return engines()[name].factory(paths)


def chosen(root: Path, cli: str | None = None) -> tuple[str, str | None]:
    """The backend to use, and what fixed it: --tts on the command line, then EPUB2EAR_TTS (or the old
    EBOOK_AUDIO_TTS), then the choice saved from the page (<data>/settings.json), then Kokoro. The second value is
    "--tts" or the variable's name when one of those set it (the page can't change it then), else None. An unknown
    name, or one that can't be used (Azure without its key), raises ValueError; a saved one of those falls back to
    Kokoro."""
    for name, source in ((cli, "--tts"), env("TTS")):
        if name:
            check_name(name)
            reason = unavailable(name)
            if reason:
                raise ValueError(reason)
            return name, source
    saved = read_settings(root).get("tts")
    return (saved if saved in engines() and not unavailable(saved) else DEFAULT_BACKEND), None


_settings_lock = threading.Lock()


def read_settings(root: Path) -> dict:
    try:
        data = json.loads((root / SETTINGS_FILE).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_setting(root: Path, key: str, value) -> None:
    with _settings_lock:
        data = {**read_settings(root), key: value}
        root.mkdir(parents=True, exist_ok=True)
        tmp = root / (SETTINGS_FILE + ".tmp")
        tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
        os.replace(tmp, root / SETTINGS_FILE)
