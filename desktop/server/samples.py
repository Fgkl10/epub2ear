"""Voice samples: each is made on its first ▶, then kept in cache/voice-samples/."""
from __future__ import annotations

import hashlib
import threading
from pathlib import Path

from ..paths import DataPaths
from ..tts.build import encode_m4a
from .errors import NotFound, Unavailable
from .speech import Speech

SAMPLE_TEXTS = {"en": "Hello! This is how I sound when I read your books aloud. I hope you enjoy listening.",
                "zh": "你好！这就是我为你朗读书籍时的声音，希望你听得开心。"}


class Samples:
    def __init__(self, paths: DataPaths, speech: Speech) -> None:
        self.root = paths.samples
        self.speech = speech
        self._lock = threading.Lock()

    def get(self, voice: str) -> Path:
        """About 5 s of the voice reading one fixed sentence."""
        backend = self.speech.backend()
        try:
            known = backend.all_voice_ids()  # Kokoro: also a voice not ticked in Settings, to hear it first (D-051)
        except RuntimeError as e:
            raise Unavailable(str(e)) from None
        if voice not in known:
            raise NotFound("No such voice")
        text = SAMPLE_TEXTS[backend.voice_language(voice) or "en"]
        digest = hashlib.sha1(text.encode()).hexdigest()[:8]
        path = self.root / backend.sample_name(voice, digest)
        with self._lock:  # two first clicks must not make the same file at once
            if not path.exists():
                self.root.mkdir(parents=True, exist_ok=True)
                try:
                    audio = backend.synth(text, voice, 1.0)
                except RuntimeError as e:  # a cloud backend failed (D-048)
                    raise Unavailable(str(e)) from None
                encode_m4a(audio, path, backend.sample_rate)
        return path

    def saved(self) -> dict:
        """How many voice samples are kept, and their size."""
        files = list(self.root.glob("*.m4a")) if self.root.is_dir() else []
        return {"count": len(files), "bytes": sum(f.stat().st_size for f in files)}

    def delete(self) -> dict:
        """Delete the kept samples; the next ▶ makes them again. Waits for a sample being made."""
        with self._lock:
            for f in self.root.glob("*.m4a") if self.root.is_dir() else []:
                f.unlink(missing_ok=True)
        return self.saved()
