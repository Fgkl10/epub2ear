"""Where the app keeps its data: library/, drafts/, cache/ and settings.json.

Nothing here runs at import. An entry point (the server's or the converter's main()) calls DataPaths.from_env() once
and passes the result on, so importing a module never picks a data folder, and tests use a folder of their own.
Model caches are not part of it: they always sit in the project (desktop/__init__.py, D-028).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import PROJECT, env


@dataclass(frozen=True)
class DataPaths:
    root: Path

    @classmethod
    def from_env(cls) -> DataPaths:
        """The project, unless EPUB2EAR_DATA (or the old EBOOK_AUDIO_DATA) points elsewhere (D-032), so a second
        server (e.g. for testing) can run without touching the first one's books."""
        return cls(Path(env("DATA")[0] or PROJECT).resolve())

    @property
    def library(self) -> Path:
        return self.root / "library"

    @property
    def drafts(self) -> Path:
        return self.root / "drafts"

    @property
    def cache(self) -> Path:
        return self.root / "cache"

    @property
    def samples(self) -> Path:
        return self.cache / "voice-samples"
