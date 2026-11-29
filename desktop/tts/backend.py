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
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal

import numpy as np

from .. import ENV_PREFIX, env

DEFAULT_BACKEND = "kokoro"
SETTINGS_FILE = "settings.json"  # in the data folder, next to library/ (written by the server's page)
ENV = ENV_PREFIX + "TTS"  # the old EBOOK_AUDIO_TTS is read too (desktop.env)


@dataclass(frozen=True)
class Voice:
    """One voice. `language` uses core/language.py's codes ("en", "zh"). `name` is the voice's own name ("Heart"),
    None for a numbered voice. `traits` are measured words ("low"/"high" pitch, "slow"/"fast" pace) that tell voices
    of the same language and gender apart (D-046)."""

    id: str
    language: str
    gender: str  # "female" | "male"
    accent: str | None = None  # "us" | "gb", for English
    name: str | None = None
    number: int | None = None
    traits: tuple[str, ...] = field(default=())

    def public(self) -> dict:
        return {"id": self.id, "gender": self.gender, "accent": self.accent, "name": self.name,
                "number": self.number, "traits": list(self.traits)}


# ---------------------------------------------------------------- assets (D-052)

class AssetNotFound(KeyError):
    """No such asset (HTTP 404)."""


class AssetRefused(ValueError):
    """The user can't do that to this asset (HTTP 400): the message says why."""


class AssetBusy(RuntimeError):
    """Not now (HTTP 409): another download is running, or this one is."""


@dataclass(frozen=True)
class Fact:
    """One short fact on an asset's row: an i18n key with its values, or plain text (a license name, "medium")."""

    key: str | None = None
    params: dict = field(default_factory=dict)
    text: str = ""

    def public(self) -> dict:
        return {"key": self.key, "params": dict(self.params), "text": self.text}


@dataclass(frozen=True)
class Asset:
    """Something an engine lets the user install and delete (a model, a downloadable voice), or tick and untick (a
    voice offered in the lists). Labels are i18n keys in desktop/web/i18n/ (keys start "engine.<id>.") or a voice,
    which the page names like the voice lists do. `voices`: the voices this asset provides, so the server refuses
    deleting it while a conversion reads with one of them."""

    id: str
    language: str | None = None  # rows are grouped by language on the page; None: no heading
    voice: Voice | None = None
    label_key: str | None = None
    label_params: dict = field(default_factory=dict)
    facts: tuple[Fact, ...] = ()
    size_bytes: int | None = None
    link: str | None = None
    link_key: str | None = None
    installed: bool = False  # a toggle: ticked
    installing: bool = False
    done_bytes: int = 0
    total_bytes: int = 0
    error: str | None = None
    deletable: bool = True
    hearable: bool = False  # ▶ plays /voices/{id}/sample
    voices: tuple[str, ...] = ()

    def public(self) -> dict:
        return {"id": self.id, "language": self.language, "voice": self.voice.public() if self.voice else None,
                "label_key": self.label_key, "label_params": dict(self.label_params),
                "facts": [f.public() for f in self.facts], "size_bytes": self.size_bytes, "link": self.link,
                "link_key": self.link_key, "installed": self.installed, "installing": self.installing,
                "done_bytes": self.done_bytes, "total_bytes": self.total_bytes, "error": self.error,
                "deletable": self.deletable, "hearable": self.hearable, "voices": list(self.voices)}


@dataclass(frozen=True)
class AssetGroup:
    """One box in Settings. kind "download": a Download / Delete button and progress per row; "toggle": a tick per
    row (install = tick, delete = untick)."""

    id: str
    kind: Literal["download", "toggle"]
    title_key: str
    about_key: str
    assets: tuple[Asset, ...] = ()
    status_key: str | None = None
    status_params: dict = field(default_factory=dict)
    confirm_delete_key: str | None = None  # given {id}

    def public(self) -> dict:
        return {"id": self.id, "kind": self.kind, "title_key": self.title_key, "about_key": self.about_key,
                "status_key": self.status_key, "status_params": dict(self.status_params),
                "confirm_delete_key": self.confirm_delete_key, "assets": [a.public() for a in self.assets]}


class Backend:
    """A speech engine. Subclasses set `id`, `name`, `sample_rate` and implement the four methods marked below.
    synth() is called from the conversion worker and from voice samples at the same time, so it must be safe to call
    from two threads (Kokoro takes a lock)."""

    id = ""
    name = ""
    sample_rate = 24000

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
    factory: Callable[[], Backend]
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


def create(name: str) -> Backend:
    check_name(name)
    return engines()[name].factory()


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
