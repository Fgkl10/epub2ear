"""AppContext: everything one server needs, wired together here and nowhere else.

main() (app.py) makes one after parsing its arguments, and create_app(ctx) gives it to the routes. Making one reads no
file and starts no thread: start() does, when the app starts. Two contexts share no drafts, jobs, backend or token, so
every test has its own. What an engine keeps in its module (installs, the model caches) is per process (D-052).
"""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from ..paths import DataPaths
from ..version import UNKNOWN
from .assets import Assets
from .auth import TokenStore
from .drafts import Drafts
from .jobs import Jobs
from .library import Library
from .samples import Samples
from .speech import Speech

DEFAULT_MAX_UPLOAD_MB = 1024


class AppContext:
    """tts: --tts. port and advertise: what the pairing QR codes point at. version: main() reads it once at start, so
    a `git pull` doesn't change what a running server reports (D-063). this_pc_only: --host 127.0.0.1, no phone can
    connect. max_upload_mb: --max-upload-mb (both D-066)."""

    def __init__(self, paths: DataPaths, tts: str | None = None, port: int = 8000,
                 advertise: str | None = None, version: str = UNKNOWN, this_pc_only: bool = False,
                 max_upload_mb: int = DEFAULT_MAX_UPLOAD_MB) -> None:
        self.paths = paths
        self.port = port
        self.this_pc_only = this_pc_only
        self.max_upload_mb = max_upload_mb
        self.advertise = advertise
        self.version = version
        self.tokens = TokenStore(paths)
        self.speech = Speech(paths, tts, busy=lambda: self.jobs.busy())  # jobs is made next, and needs speech
        self.jobs = Jobs(paths, self.speech)
        self.library = Library(paths, self.jobs.busy_books)
        self.drafts = Drafts(paths, self.speech, self.jobs, self.library)
        self.samples = Samples(paths, self.speech)
        self.assets = Assets(self.speech, self.jobs.busy_voices, self.drafts.busy_scans)

    def start(self) -> None:
        """Load the drafts and start the workers. Leftovers must be cleaned before this (D-036)."""
        self.drafts.start()
        self.jobs.start()

    def close(self, timeout: float = 10.0) -> bool:
        """For tests only: stop the workers and wait for them. Returns whether both have ended. A real Ctrl+C must
        not do this: cancelling would replace the "server restarted" message of the drafts being converted, and delay
        the exit (D-036)."""
        cleaned = self.drafts.close(timeout)  # first: a clean & convert upload still hands its job to jobs
        return self.jobs.close(timeout) and cleaned


def get_context(request: Request) -> AppContext:
    return request.app.state.ctx


Ctx = Annotated[AppContext, Depends(get_context)]  # a route parameter
