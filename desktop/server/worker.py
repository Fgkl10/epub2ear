"""One background thread that handles queued ids one at a time: cleaning has one, converting has another."""
from __future__ import annotations

import queue
import threading
import traceback
from collections.abc import Callable


class Worker:
    """Nothing runs until start(). The thread is a daemon: Ctrl+C ends the server without waiting for it (D-036)."""

    def __init__(self, handle: Callable[[str], None]) -> None:
        self._handle = handle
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
        while True:
            item_id = self._queue.get()
            if item_id is None or self._closing:
                return
            try:
                self._handle(item_id)
            except Exception:  # noqa: BLE001 - one item's failure (e.g. draft.json can't be written) mustn't end the thread
                traceback.print_exc()

    def close(self, timeout: float) -> bool:
        """For tests: skip what is still queued and wait for the current item to end. Returns whether the thread has
        ended. The server never calls this."""
        self._closing = True
        self._queue.put(None)
        if self._thread is None:
            return True
        self._thread.join(timeout)
        return not self._thread.is_alive()
