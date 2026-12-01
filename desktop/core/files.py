"""Replacing a file that another thread may be reading."""
from __future__ import annotations

import os
import time
from pathlib import Path

REPLACE_WAIT_S = 2.0  # reading a book.json takes milliseconds
REPLACE_PAUSE_S = 0.02


def replace_file(tmp: Path, target: Path) -> None:
    """os.replace(), tried again for up to REPLACE_WAIT_S while access is denied: Windows refuses to replace a file
    that is open (D-058). After that the error is raised; `target` still has its old content."""
    deadline = time.monotonic() + REPLACE_WAIT_S
    while True:
        try:
            os.replace(tmp, target)
            return
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
        time.sleep(REPLACE_PAUSE_S)
