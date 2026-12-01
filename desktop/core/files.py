"""Reading and replacing a file that another thread may be using. Windows denies access to a file in two cases: a
replacement while it is open, and a read while it is being replaced. Both are over in milliseconds (D-058, D-059)."""
from __future__ import annotations

import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

T = TypeVar("T")
WAIT_S = 2.0
PAUSE_S = 0.02


def _while_denied(action: Callable[[], T]) -> T:
    """action(), tried again for up to WAIT_S on PermissionError. After that the error is raised."""
    deadline = time.monotonic() + WAIT_S
    while True:
        try:
            return action()
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
        time.sleep(PAUSE_S)


def replace_file(tmp: Path, target: Path) -> None:
    """os.replace(), which waits for a reader of `target`. If it fails, `target` still has its old content."""
    _while_denied(lambda: os.replace(tmp, target))


def read_text(path: Path) -> str:
    """The file's text (UTF-8), which waits while the file is being replaced."""
    return _while_denied(lambda: path.read_text(encoding="utf-8"))
