"""Assets (D-052): what a part of the app lets the user download, delete or tick in Settings, such as a model or a
voice. The TTS engines (desktop/tts/) and the Chinese OCR (desktop/ocr/) both offer some. They can't import each other
(D-033), so what they share is here. The server and the page show every owner's assets with the same code.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol


@dataclass(frozen=True)
class Voice:
    """One voice. `language` uses core/language.py's codes ("en", "zh"). `name` is the voice's own name ("Heart"),
    None for a numbered voice. `traits` are measured words ("low"/"high" pitch, "slow"/"fast" pace) that tell voices
    of the same language and gender apart (D-046)."""

    id: str
    language: str
    gender: str  # "female" | "male"; "" when unknown (a Piper own voice, D-050)
    accent: str | None = None  # "us" | "gb", for English
    name: str | None = None
    number: int | None = None
    traits: tuple[str, ...] = field(default=())

    def public(self) -> dict:
        return {"id": self.id, "gender": self.gender, "accent": self.accent, "name": self.name,
                "number": self.number, "traits": list(self.traits)}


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
    """Something the user installs and deletes (a model, a downloadable voice), or ticks and unticks (a voice offered
    in the lists). Labels are i18n keys in desktop/web/i18n/ or a voice, which the page names like the voice lists do.
    `voices` and `scan_languages` say what the asset provides: the server refuses deleting it while a conversion reads
    with one of those voices, or while a scan in one of those languages is being cleaned."""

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
    removing: bool = False  # a slow delete is running: neither button is offered
    done_bytes: int = 0
    total_bytes: int = 0
    status_key: str | None = None  # what it is doing now ("Step 2 of 3"), shown before the progress
    status_params: dict = field(default_factory=dict)
    error: str | None = None
    installable: bool = True  # False: Download is not offered (it is set up outside the app)
    deletable: bool = True
    in_use: bool = False  # Delete is shown but disabled
    hearable: bool = False  # ▶ plays /voices/{id}/sample
    voices: tuple[str, ...] = ()
    scan_languages: tuple[str, ...] = ()

    def public(self) -> dict:
        return {"id": self.id, "language": self.language, "voice": self.voice.public() if self.voice else None,
                "label_key": self.label_key, "label_params": dict(self.label_params),
                "facts": [f.public() for f in self.facts], "size_bytes": self.size_bytes, "link": self.link,
                "link_key": self.link_key, "installed": self.installed, "installing": self.installing,
                "removing": self.removing, "done_bytes": self.done_bytes, "total_bytes": self.total_bytes,
                "status_key": self.status_key, "status_params": dict(self.status_params), "error": self.error,
                "installable": self.installable, "deletable": self.deletable, "in_use": self.in_use,
                "hearable": self.hearable, "voices": list(self.voices),
                "scan_languages": list(self.scan_languages)}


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


class AssetOwner(Protocol):
    """What the server needs from a part of the app that has assets."""

    def asset_groups(self) -> list[AssetGroup]: ...

    def install_asset(self, asset_id: str) -> None:
        """Start installing (a download runs in a background thread: poll asset_groups()) or tick. Nothing happens
        when it is there already. Raises AssetNotFound, AssetRefused or AssetBusy."""

    def delete_asset(self, asset_id: str) -> None:
        """Delete or untick. The server has already refused it while something uses what the asset provides. Raises
        AssetNotFound, AssetRefused or AssetBusy."""
