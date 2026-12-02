"""The performance counter (QPC) that PresentMon stamps frames with.

A capture recorded with PresentMon's --qpc_time carries every frame's counter value, so a moment
marked with now() (a line appearing in a game's log, say) lines up with the frames to well under
a millisecond, not the 100 ms or more that starting PresentMon itself takes. Off Windows (tests)
the same functions run on time.perf_counter_ns(), at Windows' usual 10 MHz.
"""

from __future__ import annotations

import sys
import time

_FALLBACK_HZ = 10_000_000  # what QueryPerformanceFrequency returns on Windows 10 and later
_hz: int | None = None


def _windows_counter(name: str) -> int | None:
    if sys.platform != "win32":
        return None
    import ctypes

    value = ctypes.c_longlong()
    try:
        ok = getattr(ctypes.windll.kernel32, name)(ctypes.byref(value))
    except (AttributeError, OSError):
        return None
    return value.value if ok else None


def frequency() -> int:
    """Counter ticks per second."""
    global _hz
    if _hz is None:
        _hz = _windows_counter("QueryPerformanceFrequency") or _FALLBACK_HZ
    return _hz


def ticks() -> int:
    """The counter now, in ticks."""
    value = _windows_counter("QueryPerformanceCounter")
    if value is None:
        return time.perf_counter_ns() * frequency() // 1_000_000_000
    return value


def now() -> float:
    """The counter now, in seconds."""
    return ticks() / frequency()
