"""The quick system test: what system tweaks claim to change, measured by Frametrace itself.

No game and no hotkey. Three short loops, each a mechanism the tweaks act on:

- **Sleep(1)** with a 1 ms timer request, as games ask for it: how long a 1 ms sleep really
  takes (timer resolution, dynamic tick, timer coalescing, power states).
- **Timer wake-up delay**: a high-resolution timer set 1 ms ahead, and how late the thread
  wakes after it fires (idle states, core parking, power throttling, interrupt handling).
- **A steady frame loop** at 240 Hz: a fixed piece of CPU work, then a wait for the next
  frame's deadline. How long the work takes (clocks: power plan, minimum processor state) and
  how late each frame starts (pacing under load: background work, scheduling).

Every metric is lower-is-better. A test takes `SECONDS` (12 s), runs in its own process so the
window's thread doesn't disturb it, and is repeated: a tweak counts as better or worse only
when every one of its runs beat (or lost to) every baseline run. Not measured here: DPC and
ISR times (LatencyMon), GPU-side effects, a foreground window's boost, the network. A preset
still has to show in frame times (docs/project/system-tweaks.md).

Stdlib only; Windows for the real clock, a fake one in the tests.
"""

from __future__ import annotations

import gc
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

SECONDS = 12.0
FRAME_HZ = 240
WORK_UNITS = 20_000  # one frame's CPU work: about 1 ms of plain Python on a recent desktop CPU
CREATE_NO_WINDOW = 0x08000000

# key, label, unit, digits. Every one is lower-is-better.
METRICS = (
    ("sleep_mean", "Sleep(1), mean", "ms", 3),
    ("sleep_p99", "Sleep(1), 99th percentile", "ms", 3),
    ("wake_p50", "Timer wake-up delay, median", "µs", 0),
    ("wake_p99", "Timer wake-up delay, 99th percentile", "µs", 0),
    ("work_p50", "CPU work per frame, median", "ms", 3),
    ("pace_p99", "Frame start delay, 99th percentile", "ms", 3),
)
LABELS = {key: label for key, label, _, _ in METRICS}
# The metrics that decide whether the PC drifted between the first and last baseline.
DRIFT_KEYS = ("wake_p99", "work_p50", "pace_p99")


class WindowsClock:
    """QueryPerformanceCounter, Sleep, timeBeginPeriod and a high-resolution waitable timer,
    through their own WinDLL handles (argtypes set here don't leak into other modules)."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self.ct = ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k32, self.winmm = k32, ctypes.WinDLL("winmm")
        k32.QueryPerformanceCounter.argtypes = [ctypes.POINTER(ctypes.c_longlong)]
        k32.CreateWaitableTimerExW.restype = wintypes.HANDLE
        k32.CreateWaitableTimerExW.argtypes = [
            ctypes.c_void_p, ctypes.c_wchar_p, wintypes.DWORD, wintypes.DWORD,
        ]  # fmt: skip
        k32.SetWaitableTimer.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(ctypes.c_longlong), wintypes.LONG,
            ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL,
        ]  # fmt: skip
        k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.Sleep.argtypes = [wintypes.DWORD]
        freq = ctypes.c_longlong()
        k32.QueryPerformanceFrequency(ctypes.byref(freq))
        self.freq = float(freq.value)
        self._qpc = ctypes.c_longlong()
        self._due = ctypes.c_longlong()
        # CREATE_WAITABLE_TIMER_HIGH_RESOLUTION (Windows 10 1803+); a plain timer before that
        self.timer = k32.CreateWaitableTimerExW(None, None, 0x2, 0x1F0003)
        self.high_resolution = bool(self.timer)
        if not self.timer:
            self.timer = k32.CreateWaitableTimerExW(None, None, 0, 0x1F0003)

    def now(self) -> float:
        self.k32.QueryPerformanceCounter(self.ct.byref(self._qpc))
        return self._qpc.value / self.freq

    def begin(self) -> None:
        self.winmm.timeBeginPeriod(1)  # what games ask for

    def end(self) -> None:
        self.winmm.timeEndPeriod(1)
        if self.timer:
            self.k32.CloseHandle(self.timer)

    def sleep_ms(self, ms: int) -> None:
        self.k32.Sleep(ms)

    def wait_until(self, t: float) -> None:
        rel = t - self.now()
        if rel <= 0:
            return
        self._due.value = -max(1, int(rel * 1e7))  # 100 ns units; negative means relative
        self.k32.SetWaitableTimer(self.timer, self.ct.byref(self._due), 0, None, None, False)
        self.k32.WaitForSingleObject(self.timer, 0xFFFFFFFF)


def work(units: int) -> int:
    """A fixed piece of CPU work: a linear congruential generator, nothing to optimize away."""
    x = 1
    for _ in range(units):
        x = (x * 1103515245 + 12345) & 0xFFFFFFFF
    return x


def percentile(values: list[float], q: float) -> float:
    """Linear interpolation between closest ranks (q in 0-100)."""
    if not values:
        return math.nan
    s = sorted(values)
    pos = (len(s) - 1) * q / 100
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def measure(clock, seconds: float = SECONDS, work_fn=work) -> dict:
    """One test on this clock: a quarter of the time Sleep(1), a quarter the timer wake-up,
    half the frame loop. Returns {"version", "seconds", "metrics", "samples", "high_resolution"}."""
    sleeps, wakes, works, delays = [], [], [], []
    gc_was = gc.isenabled()
    gc.disable()  # a collection mid-loop would read as a hitch of the PC
    clock.begin()
    try:
        end = clock.now() + seconds * 0.25
        while clock.now() < end:
            t0 = clock.now()
            clock.sleep_ms(1)
            sleeps.append((clock.now() - t0) * 1000)
        end = clock.now() + seconds * 0.25
        while clock.now() < end:
            due = clock.now() + 0.001
            clock.wait_until(due)
            wakes.append(max(0.0, clock.now() - due) * 1e6)
        period = 1 / FRAME_HZ
        end = clock.now() + seconds * 0.5
        deadline = clock.now() + period
        while clock.now() < end:
            w0 = clock.now()
            work_fn(WORK_UNITS)
            works.append((clock.now() - w0) * 1000)
            clock.wait_until(deadline)
            started = clock.now()
            delays.append(max(0.0, started - deadline) * 1000)
            deadline += period
            if started - deadline > period:  # far behind (a long stall): start again from now
                deadline = started + period
    finally:
        clock.end()
        if gc_was:
            gc.enable()
    metrics = {
        "sleep_mean": sum(sleeps) / len(sleeps) if sleeps else math.nan,
        "sleep_p99": percentile(sleeps, 99),
        "wake_p50": percentile(wakes, 50),
        "wake_p99": percentile(wakes, 99),
        "work_p50": percentile(works, 50),
        "pace_p99": percentile(delays, 99),
    }
    return {
        "version": 1,
        "seconds": seconds,
        "metrics": {k: round(v, 6) for k, v in metrics.items()},
        "samples": {"sleep": len(sleeps), "wake": len(wakes), "frames": len(works)},
        "high_resolution": bool(getattr(clock, "high_resolution", False)),
    }


def run_here(seconds: float = SECONDS) -> dict:
    """One test in this process (Windows only)."""
    if sys.platform != "win32":
        raise OSError("The system test runs on Windows only.")
    return measure(WindowsClock(), seconds)


def run_process(seconds: float = SECONDS) -> dict:
    """One test in a fresh process, so the window's own thread can't disturb it."""
    fd, name = tempfile.mkstemp(prefix="frametrace-systest-", suffix=".json")
    os.close(fd)
    out = Path(name)
    try:
        args = [sys.executable, "-m", "frametrace", "systest", "--seconds", str(seconds)]
        r = subprocess.run(
            [*args, "--json", str(out)],
            cwd=str(Path(__file__).resolve().parent.parent),
            capture_output=True,
            text=True,
            timeout=seconds * 4 + 60,
            check=False,
            creationflags=CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        if r.returncode != 0:
            raise OSError((r.stderr or r.stdout).strip() or "the system test failed")
        return json.loads(out.read_text(encoding="utf-8"))
    finally:
        try:
            out.unlink()
        except OSError:
            pass


# --- comparing runs --------------------------------------------------------------------------


@dataclass
class Row:
    key: str
    label: str
    unit: str
    digits: int
    a: float  # median of the A runs
    b: float
    verdict: str  # better, worse or same

    @property
    def change(self) -> float | None:
        """B against A, in percent."""
        if not self.a or math.isnan(self.a) or math.isnan(self.b):
            return None
        return (self.b / self.a - 1) * 100


def _values(runs: list[dict], key: str) -> list[float]:
    out = []
    for r in runs:
        v = (r.get("metrics") or {}).get(key)
        if isinstance(v, (int, float)) and not math.isnan(v):
            out.append(float(v))
    return out


def compare(a_runs: list[dict], b_runs: list[dict]) -> list[Row]:
    """Each metric's median for A and B, and a verdict that needs no noise band: better when
    every B run beat every A run, worse when every one lost, same otherwise."""
    rows = []
    for key, label, unit, digits in METRICS:
        a, b = _values(a_runs, key), _values(b_runs, key)
        if not a or not b:
            continue
        if max(b) < min(a):
            verdict = "better"
        elif min(b) > max(a):
            verdict = "worse"
        else:
            verdict = "same"
        rows.append(Row(key, label, unit, digits, percentile(a, 50), percentile(b, 50), verdict))
    return rows


def drifted(first: list[dict], again: list[dict]) -> list[str]:
    """Metrics that moved between the first and last baseline: the PC changed during the
    session, and small results deserve less trust."""
    return [r.label for r in compare(first, again) if r.key in DRIFT_KEYS and r.verdict != "same"]


def fmt(v: float, digits: int) -> str:
    return "n/a" if v is None or math.isnan(v) else f"{v:.{digits}f}"


def summary_line(rows: list[Row]) -> str:
    """'Timer wake-up delay, 99th percentile 61 → 48 µs (−21%, better)' for each metric that
    moved, or that nothing did."""
    moved = [r for r in rows if r.verdict != "same"]
    if not moved:
        return "no clear change"
    parts = []
    for r in moved:
        ch = r.change
        pct = "" if ch is None else f"{ch:+.0f}%, ".replace("-", "−")
        parts.append(
            f"{r.label} {fmt(r.a, r.digits)} → {fmt(r.b, r.digits)} {r.unit} ({pct}{r.verdict})"
        )
    return " · ".join(parts)


def describe(result: dict) -> str:
    """One test as text, for the command line."""
    m = result.get("metrics") or {}
    lines = [f"Frametrace system test ({result.get('seconds', SECONDS):g} s)"]
    for key, label, unit, digits in METRICS:
        lines.append(f"  {label:<38} {fmt(m.get(key, math.nan), digits):>9} {unit}")
    if not result.get("high_resolution", True):
        lines.append("  (no high-resolution timer on this Windows: wake-up times are coarse)")
    return "\n".join(lines)


def cli(seconds: float, json_path: str | None) -> int:
    try:
        result = run_here(seconds)
    except OSError as e:
        print(e)
        return 1
    if json_path:
        Path(json_path).write_text(json.dumps(result), encoding="utf-8")
    print(describe(result))
    return 0


def now_stamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S")
