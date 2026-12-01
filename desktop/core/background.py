"""One install at a time in a background thread: what every installer in Settings shares (Kokoro v1.1-zh, the Piper
voices, the Chinese OCR).

An installer holds a BackgroundInstall. It still decides what "installed" means, what its progress is and which files
a delete removes.
"""
from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager


class InstallBusy(RuntimeError):
    """An install is running: this has to wait for it."""


class BackgroundInstall:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.item: str | None = None  # what is being installed now
        self.errors: dict[str, str] = {}  # item -> why its last install failed

    def start(self, item: str, work: Callable[[], None], prepare: Callable[[], bool], busy: str) -> bool:
        """Run work() in a background thread. prepare() runs first, under the lock: it returns False when there is
        nothing to install, or raises to refuse. Returns whether an install started. Raises InstallBusy(busy) while
        another one runs. An exception from work() becomes the item's error."""
        with self.lock:
            if self.item is not None:
                raise InstallBusy(busy)
            if not prepare():
                return False
            self.errors.pop(item, None)
            self.item = item
        threading.Thread(target=self._run, args=(item, work), daemon=True).start()
        return True

    def _run(self, item: str, work: Callable[[], None]) -> None:
        try:
            work()
        except Exception as e:  # noqa: BLE001 - shown on the Settings page
            self.errors[item] = str(e)
        finally:
            self.item = None

    @contextmanager
    def deleting(self, item: str, busy: str) -> Iterator[None]:
        """Hold off installs while the block deletes the item (or marks it as being deleted), then forget its error.
        Raises InstallBusy(busy) while the item itself is being installed."""
        with self.lock:
            if self.item == item:
                raise InstallBusy(busy)
            yield
            self.errors.pop(item, None)
