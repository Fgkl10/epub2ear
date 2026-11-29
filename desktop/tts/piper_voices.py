"""Piper's voices (D-050): a fixed catalog the user downloads from Settings, and the user's own voice files.

Catalog voices come from https://huggingface.co/rhasspy/piper-voices into the Hugging Face cache inside the project
(models/huggingface/, D-028), one voice at a time, in a background thread. The catalog is written here, so listing
voices never needs the network. It holds the single-speaker en_US, en_GB and zh_CN voices of medium or high quality.
Each voice's gender and license come from its MODEL_CARD; where the card doesn't say the gender (chaowen, joe, amy),
it was read from the measured pitch. en_US-sam (a non-binary voice) is left out because the clients name a voice
woman or man.

Own voices: every models/piper/<name>.onnx with its <name>.onnx.json next to it (a Piper voice trained or downloaded
by the user). The config says the language; the gender isn't known, so the clients show the id only.
"""
from __future__ import annotations

import json
import os
import re
import threading
from dataclasses import dataclass
from pathlib import Path

from .. import MODELS

REPO = "rhasspy/piper-voices"
OWN_DIR = MODELS / "piper"  # own voices; also where Piper keeps its Chinese g2pW model (models/piper/g2pW/)
CARD_URL = "https://huggingface.co/rhasspy/piper-voices/blob/main/{path}/MODEL_CARD"
_LOCALES = {"en_US": ("en", "us"), "en_GB": ("en", "gb"), "zh_CN": ("zh", None)}


@dataclass(frozen=True)
class CatalogVoice:
    id: str  # Piper's key, e.g. en_US-amy-medium
    name: str
    gender: str  # "female" | "male"
    size_bytes: int  # the .onnx file
    license: str  # the dataset license from the model card, in short

    @property
    def locale(self) -> str:
        return self.id.split("-")[0]

    @property
    def language(self) -> str:
        return _LOCALES[self.locale][0]

    @property
    def accent(self) -> str | None:
        return _LOCALES[self.locale][1]

    @property
    def quality(self) -> str:
        return self.id.rsplit("-", 1)[1]

    @property
    def path(self) -> str:
        """The voice's folder in the repo: en/en_US/amy/medium."""
        locale, name, quality = self.id.split("-")
        return f"{locale.split('_')[0]}/{locale}/{name}/{quality}"

    @property
    def files(self) -> tuple[str, str]:
        return f"{self.path}/{self.id}.onnx", f"{self.path}/{self.id}.onnx.json"


_SEE = "see the model card"
CATALOG: list[CatalogVoice] = [
    CatalogVoice("en_US-amy-medium", "Amy", "female", 63_221_984, _SEE),
    CatalogVoice("en_US-bryce-medium", "Bryce", "male", 63_531_379, "public domain"),
    CatalogVoice("en_US-hfc_female-medium", "HFC", "female", 63_221_984, "CC BY-NC-SA 4.0"),
    CatalogVoice("en_US-hfc_male-medium", "HFC", "male", 63_201_294, "CC BY-NC-SA 4.0"),
    CatalogVoice("en_US-hifi_tts_92-medium", "Cori (Hi-Fi TTS)", "female", 63_221_984, "CC BY 4.0"),
    CatalogVoice("en_US-joe-medium", "Joe", "male", 63_221_984, "CC0"),
    CatalogVoice("en_US-john-medium", "John", "male", 63_531_379, "public domain"),
    CatalogVoice("en_US-kathleen-medium", "Kathleen", "female", 63_221_984, "CC0"),
    CatalogVoice("en_US-kristin-medium", "Kristin", "female", 63_531_379, "public domain"),
    CatalogVoice("en_US-kusal-medium", "Kusal", "male", 63_201_294, _SEE),
    CatalogVoice("en_US-lessac-medium", "Lessac", "female", 63_201_294, "research only (Blizzard 2013)"),
    CatalogVoice("en_US-lessac-high", "Lessac", "female", 113_895_201, "research only (Blizzard 2013)"),
    CatalogVoice("en_US-ljspeech-medium", "LJ", "female", 63_531_379, "public domain"),
    CatalogVoice("en_US-ljspeech-high", "LJ", "female", 114_199_011, "public domain"),
    CatalogVoice("en_US-mike-medium", "Mike", "male", 63_221_984, "CC0"),
    CatalogVoice("en_US-norman-medium", "Norman", "male", 63_531_379, "public domain"),
    CatalogVoice("en_US-reza_ibrahim-medium", "Reza Ibrahim", "male", 63_511_038, "CC0"),
    CatalogVoice("en_US-ryan-medium", "Ryan", "male", 63_221_984, "CC BY-NC-SA 4.0"),
    CatalogVoice("en_US-ryan-high", "Ryan", "male", 120_786_792, "CC BY-NC-SA 4.0"),
    CatalogVoice("en_GB-alan-medium", "Alan", "male", 63_201_294, _SEE),
    CatalogVoice("en_GB-alba-medium", "Alba", "female", 63_221_984, "CC BY 4.0"),
    CatalogVoice("en_GB-cori-medium", "Cori", "female", 63_221_984, "CC BY 4.0"),
    CatalogVoice("en_GB-cori-high", "Cori", "female", 114_219_352, "public domain"),
    CatalogVoice("en_GB-jenny_dioco-medium", "Jenny", "female", 63_221_984, _SEE),
    CatalogVoice("en_GB-northern_english_male-medium", "Northern English", "male", 63_221_984, "CC BY-SA 4.0"),
    CatalogVoice("zh_CN-chaowen-medium", "Chaowen", "male", 63_221_984, "CC0"),
    CatalogVoice("zh_CN-huayan-medium", "Huayan", "female", 63_201_294, "unknown"),
    CatalogVoice("zh_CN-xiao_ya-medium", "Xiaoya", "female", 63_221_984, "non-commercial (BZNSYP)"),
]
BY_ID = {v.id: v for v in CATALOG}
# The default for a language, when installed; else its first installed voice
PREFERRED = {"en": "en_US-hifi_tts_92-medium", "zh": "zh_CN-chaowen-medium"}


def card_url(voice: CatalogVoice) -> str:
    return CARD_URL.format(path=voice.path)


def _cached(file: str) -> str | None:
    """The local path of one repo file in the Hugging Face cache, or None."""
    try:
        from huggingface_hub import try_to_load_from_cache
    except ImportError:  # CI installs no TTS packages (D-013)
        return None
    p = try_to_load_from_cache(REPO, file)
    return p if isinstance(p, str) else None


def _hub_download(file: str) -> str:
    from huggingface_hub import hf_hub_download

    return hf_hub_download(REPO, file)


def installed_paths(voice_id: str) -> tuple[Path, Path] | None:
    """(model, config) of a downloaded catalog voice, or None."""
    v = BY_ID.get(voice_id)
    if v is None:
        return None
    model, config = (_cached(f) for f in v.files)
    return (Path(model), Path(config)) if model and config else None


@dataclass(frozen=True)
class OwnVoice:
    id: str
    language: str
    accent: str | None
    model: Path
    config: Path


_SAFE = re.compile(r"[^A-Za-z0-9_.-]+")


def own_voices(folder: Path | None = None) -> list[OwnVoice]:
    """The user's own voices in models/piper/, in name order. A file whose config is missing, unreadable or in a
    language the app doesn't read is skipped. An id that clashes with a catalog voice is skipped too."""
    folder = folder or OWN_DIR
    found = []
    for model in sorted(folder.glob("*.onnx")) if folder.is_dir() else []:
        config = model.with_name(model.name + ".json")
        try:
            code = json.loads(config.read_text(encoding="utf-8"))["language"]["code"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if code not in _LOCALES:
            continue
        vid = _SAFE.sub("_", model.stem)  # ids go into sample file names (D-048)
        if vid in BY_ID or any(o.id == vid for o in found):
            continue
        found.append(OwnVoice(vid, *_LOCALES[code], model, config))
    return found


class PiperVoices:
    """Download / delete catalog voices, one download at a time, in a background thread."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.installing: str | None = None  # the voice being downloaded
        self.errors: dict[str, str] = {}

    def _done_bytes(self) -> int:
        """What has arrived of the download so far (*.incomplete blobs; xet transfers write only at the end)."""
        blobs = Path(os.environ["HF_HOME"]) / "hub" / ("models--" + REPO.replace("/", "--")) / "blobs"
        return sum(f.stat().st_size for f in blobs.glob("*.incomplete")) if blobs.is_dir() else 0

    def status(self) -> list[dict]:
        own = own_voices()
        rows = []
        for v in CATALOG:
            busy = self.installing == v.id
            rows.append({"id": v.id, "name": v.name, "language": v.language, "accent": v.accent, "gender": v.gender,
                         "quality": v.quality, "size_bytes": v.size_bytes, "license": v.license,
                         "card_url": card_url(v), "own": False, "installing": busy,
                         "installed": not busy and installed_paths(v.id) is not None,
                         "done_bytes": min(self._done_bytes(), v.size_bytes) if busy else 0,
                         "error": self.errors.get(v.id)})
        for o in own:
            rows.append({"id": o.id, "name": o.id, "language": o.language, "accent": o.accent, "gender": None,
                         "quality": None, "size_bytes": o.model.stat().st_size, "license": None, "card_url": None,
                         "own": True, "installing": False, "installed": True, "done_bytes": 0, "error": None})
        return rows

    def install(self, voice_id: str) -> bool:
        """Start a download. False when the voice is already downloaded. Raises KeyError for an unknown voice and
        RuntimeError while another voice is downloading."""
        if voice_id not in BY_ID:
            raise KeyError(voice_id)
        with self.lock:
            if self.installing:
                raise RuntimeError("Another Piper voice is downloading: wait for it to finish")
            if installed_paths(voice_id):
                return False
            self.installing = voice_id
            self.errors.pop(voice_id, None)
        threading.Thread(target=self._download, args=(voice_id,), daemon=True).start()
        return True

    def _download(self, voice_id: str) -> None:
        try:
            for f in BY_ID[voice_id].files:
                _hub_download(f)
        except Exception as e:  # noqa: BLE001 - shown on the Settings page
            self.errors[voice_id] = f"Download failed: {e}"
        finally:
            self.installing = None

    def remove(self, voice_id: str) -> None:
        """Delete a downloaded catalog voice's files. Raises KeyError for an unknown voice, RuntimeError while it
        downloads."""
        if voice_id not in BY_ID:
            raise KeyError(voice_id)
        with self.lock:
            if self.installing == voice_id:
                raise RuntimeError("This voice is still downloading")
            for f in BY_ID[voice_id].files:
                p = _cached(f)
                if p:  # a snapshot entry: a symlink to its blob, or (no symlinks on Windows) the file itself
                    path = Path(p)
                    blob = path.resolve()
                    path.unlink(missing_ok=True)
                    if blob != path:
                        blob.unlink(missing_ok=True)
            self.errors.pop(voice_id, None)
