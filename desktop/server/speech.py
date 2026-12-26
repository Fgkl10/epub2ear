"""The TTS backend in use (D-045): made on first use, switched from the page, and checked before a conversion."""
from __future__ import annotations

import threading
from collections.abc import Callable

from ..paths import DataPaths
from ..tts.backend import Backend, chosen, create, engines, save_setting
from ..tts.backend import unavailable as backend_unavailable
from .errors import Conflict, Invalid, NotFound, Unavailable
from .rules import pick_voice


class Speech:
    """cli: epub2ear-server --tts. busy: says whether a conversion is queued or running, which refuses a switch."""

    def __init__(self, paths: DataPaths, cli: str | None, busy: Callable[[], bool]) -> None:
        self.paths = paths
        self.cli = cli
        self.tts: Backend | None = None  # backend(): made on first use
        self.fixed_by: str | None = None  # "--tts" / the environment variable when one of them chose the backend
        self._busy = busy
        self._lock = threading.Lock()

    def check_choice(self) -> None:
        """At server start, so a typo in --tts or EPUB2EAR_TTS stops the server instead of the first conversion.
        Raises ValueError."""
        chosen(self.paths.root, self.cli)

    def backend(self) -> Backend:
        """The one TTS backend, shared by every job and voice sample. Made on first use from the setting
        (backend.chosen); its model loads with the first sentence and stays loaded (D-031)."""
        with self._lock:
            if self.tts is None:
                name, self.fixed_by = chosen(self.paths.root, self.cli)
                self.tts = create(name, self.paths)
            return self.tts

    def engine(self, engine_id: str) -> Backend:
        """The backend in use when it is that engine (so a delete frees what it has loaded), else a fresh one: an
        engine's assets live in its module, and creating a backend loads nothing."""
        if engine_id not in engines():
            raise NotFound("No such TTS engine")
        current = self.tts
        return current if current is not None and current.id == engine_id else create(engine_id, self.paths)

    def setting(self) -> dict:
        current = self.backend()
        backends = []
        for n, info in engines().items():
            reason = backend_unavailable(n)
            backends.append({"id": n, "name": info.name, "available": reason is None, "reason": reason,
                             "note_key": info.note_key})
        return {"backend": current.id, "fixed_by": self.fixed_by, "backends": backends}

    def choose(self, name: str) -> dict:
        """The page's backend choice: saved in <data>/settings.json and used from now on. Refused when --tts or
        EPUB2EAR_TTS chose it, and while a conversion is queued or running. A backend that can't be used (Azure
        without its key, or a key Azure rejects: its voice list is fetched here) is refused with the reason (D-048)."""
        if name not in engines():
            raise Invalid(f"Unknown TTS backend {name}: choose one of {', '.join(engines())}")
        current = self.backend()  # fixed_by is known once the backend exists
        if self.fixed_by:
            raise Conflict(f"The TTS backend was set with {self.fixed_by} when the server started")
        reason = backend_unavailable(name)
        if reason:
            raise Invalid(reason)
        if name != current.id:
            made = create(name, self.paths)
            try:
                made.voices()  # Azure: fetches the voice list, so a wrong key or region fails now, not at /info
            except RuntimeError as e:
                raise Invalid(str(e)) from None
            self._switch(made)
        save_setting(self.paths.root, "tts", name)
        return self.setting()

    def _switch(self, made: Backend) -> None:
        """Use another backend from now on; the old one's model is freed (D-045)."""
        if self._busy():
            raise Conflict("A conversion is queued or running: wait for it or cancel it first")
        with self._lock:
            old, self.tts = self.tts, made
        if old is not None and old.id != made.id:
            old.unload()

    def check_options(self, voice: str | None, speed: float, convert: bool = True) -> None:
        """voice None or "": the backend's default for the book's language, chosen when the language is known.
        convert: the book will be read, so the backend needs a voice (Piper may have none yet, D-050); cleaning alone
        doesn't."""
        backend = self.backend()
        try:
            ids = backend.voice_ids()
        except RuntimeError as e:  # Azure's list not reachable (and none saved): a 503, not a crash (D-048)
            raise Unavailable(str(e)) from None
        if voice and voice not in ids:
            raise Invalid(f"Unknown voice {voice}")
        if convert and not ids:
            raise Invalid(backend.no_voices_message())
        if not 0.5 <= speed <= 2.0:
            raise Invalid("Speed must be between 0.5 and 2.0")

    def start_voice(self, lang: str, prefer: list[str]) -> dict:
        """What a voice picker shows when `lang` is picked (D-078). The engine's first language when it has no voice
        for `lang`."""
        tts = self.backend()
        try:
            languages = tts.languages()  # empty for Piper before a download
            if lang not in languages and languages:
                lang = languages[0]
            return {"language": lang, "voice": pick_voice(tts, lang, prefer)}
        except RuntimeError as e:  # a cloud backend's voice list couldn't be fetched (D-048)
            raise Unavailable(str(e)) from None

    def voices(self) -> dict:
        """/info's voice fields."""
        tts = self.backend()
        try:
            return {"voices": tts.voice_ids(), "default_voice": tts.default_voice("en"),
                    "languages": [{"code": lang, "voices": tts.voice_ids(lang),
                                   "default_voice": tts.default_voice(lang),
                                   # a voice of unknown gender (a Piper own voice, D-050) has no details: shown as
                                   # its id
                                   "voice_details": [v.public() for v in tts.voices(lang) if v.gender]}
                                  for lang in tts.languages()]}
        except RuntimeError as e:  # a cloud backend's voice list couldn't be fetched (D-048)
            raise Unavailable(str(e)) from None
