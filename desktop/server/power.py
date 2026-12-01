"""Keep Windows from sleeping while there is work to do (D-070). Requests from a phone don't count as activity, so
without this the PC sleeps in the middle of a conversion."""
from __future__ import annotations

import ctypes
import sys

ES_CONTINUOUS = 0x80000000  # until the next call, instead of only restarting the idle timer
ES_SYSTEM_REQUIRED = 0x00000001  # the PC stays awake; the screen can still turn off


def keep_awake(on: bool) -> None:
    """Ask Windows to stay awake, or take that back. Windows keeps one request per thread, so the thread that turned
    it on must turn it off. Does nothing on other systems. A failure is only printed: the work goes on."""
    if sys.platform != "win32":
        return
    try:
        set_state = ctypes.WinDLL("kernel32").SetThreadExecutionState
        set_state.argtypes = [ctypes.c_uint]  # ES_CONTINUOUS doesn't fit the default signed int
        set_state.restype = ctypes.c_uint
        ok = set_state(ES_CONTINUOUS | ES_SYSTEM_REQUIRED if on else ES_CONTINUOUS) != 0
    except (OSError, AttributeError):
        ok = False
    if not ok:
        print("Couldn't ask Windows to stay awake: it may sleep during long work." if on
              else "Couldn't tell Windows that it may sleep again.")
