"""Desktop component. Importing it points the model caches into the project (D-028).

Kokoro (Hugging Face) and docTR read these variables when they are first imported, so they are set here,
before any desktop module imports them. A value already set in the environment wins.

Packages (D-033): core (book text) <- ocr, tts <- server; web holds the page files the server serves.
"""
import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent  # the repository folder; paths below never depend on module depth
MODELS = PROJECT / "models"
os.environ.setdefault("HF_HOME", str(MODELS / "huggingface"))
os.environ.setdefault("DOCTR_CACHE_DIR", str(MODELS / "doctr"))

ENV_PREFIX = "EPUB2EAR_"
OLD_ENV_PREFIX = "EBOOK_AUDIO_"  # the names before the rename (D-048), still read


def env(name: str) -> tuple[str | None, str]:
    """Our setting `name` ("DATA", "TTS", ...) from the environment: EPUB2EAR_<name>, else the old
    EBOOK_AUDIO_<name>. Returns the value (None when neither is set) and the variable it came from
    (the new name when neither is set)."""
    for var in (ENV_PREFIX + name, OLD_ENV_PREFIX + name):
        value = os.environ.get(var)
        if value:
            return value, var
    return None, ENV_PREFIX + name
