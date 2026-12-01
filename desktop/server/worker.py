"""One background thread that handles queued ids one at a time: cleaning has one, converting has another."""
from __future__ import annotations

import queue
import threading
import traceback
from collections.abc import Callable

from . import power


class Worker:
    """Nothing runs until start(). The thread is a daemon: Ctrl+C ends the server without waiting for it (D-036).
    It keeps the PC awake until its queue has been empty for linger_s seconds. keep_awake is only called in that
    thread (D-070)."""

    def __init__(self, handle: Callable[[str], None], keep_awake: Callable[[bool], None] | None = None,
                 linger_s: float = 0) -> None:
        self._handle = handle
        self._keep_awake = keep_awake or power.keep_awake
        self._linger_s = linger_s
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._closing = False

    def put(self, item_id: str) -> None:
        self._queue.put(item_id)

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def _run(self) -> None:
        awake = False
        try:
            while True:
                try:
                    # Awake: only wait linger_s for another item (0: don't wait). Else wait for as long as it takes
                    item_id = self._queue.get(timeout=self._linger_s if awake else None)
                except queue.Empty:
                    self._keep_awake(False)  # an item added just now is taken next, which turns it on again
                    awake = False
                    continue
                if item_id is None or self._closing:
                    return
                if not awake:
                    self._keep_awake(True)
                    awake = True
                try:
                    self._handle(item_id)
                except Exception:  # noqa: BLE001 - one item's failure (e.g. draft.json can't be written) mustn't end the thread
                    traceback.print_exc()
        finally:
            if awake:
                self._keep_awake(False)

    def close(self, timeout: float) -> bool:
        """For tests: skip what is still queued and wait for the current item to end. Returns whether the thread has
        ended. The server never calls this."""
        self._closing = True
        self._queue.put(None)
        if self._thread is None:
            return True
        self._thread.join(timeout)
        return not self._thread.is_alive()
