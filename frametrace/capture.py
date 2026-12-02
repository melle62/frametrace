"""Recording controller: start/stop PresentMon, pick the game, analyze, save the result.

One recording at a time. start()/stop()/toggle() can be called from any thread (the
hotkey thread, a timer, the GUI); work happens on worker threads and progress is
reported through on_event(kind, payload):

    "started"   {"foreground": name or None, "length_s": int or None, "folder": Path}
    "stopping"  {}
    "done"      {"result": dict, "folder": Path, "report": str}
    "error"     {"message": str}
    "cancelled" {}

A marked recording (CaptureSettings.marked, used by extensions) is recorded on the performance
counter (clock.py), so the caller can stop it with a Window of moments it marked with
clock.now(): only the frames inside the window are analyzed, and each section gets its own
numbers (result.json "sections").
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import math
import os
import re
import shutil
import statistics
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path

from frametrace import (
    analyze,
    clock,
    columns,
    game,
    gamesettings,
    goals,
    presentmon,
    process,
    report,
    sysinfo,
    trace,
    tweaks,
)

log = logging.getLogger(__name__)
CREATE_NO_WINDOW = 0x08000000
DEFAULT_ROOT = Path.home() / "Documents" / "Frametrace" / "captures"
STOP_TIMEOUT_S = 15


class CaptureError(RuntimeError):
    pass


@dataclass
class CaptureSettings:
    length_s: int | None = 30  # None = manual: runs until stopped
    process_name: str | None = None  # None = auto-detect
    goal: str = goals.DEFAULT_GOAL  # see goals.GOALS
    target_fps: int | None = None  # for the "target" goal; None = display refresh rate
    benchmark: str | None = None  # the user's tag for the scene, e.g. "Mirage Benchmark"
    marked: bool = False  # record on the performance counter, for stop(window) (extensions)
    origin: str | None = None  # the extension that made the run, e.g. "cs2-auto 0.1.0"


@dataclass
class Section:
    """A marked part of a run, in clock.now() seconds."""

    id: str
    name: str
    start: float
    end: float


@dataclass
class Window:
    """The measured part of a marked recording and its sections, in clock.now() seconds."""

    start: float
    end: float
    sections: list[Section] = field(default_factory=list)


def _popen_flags() -> int:
    return CREATE_NO_WINDOW if os.name == "nt" else 0


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_")[:40] or "capture"


class Recorder:
    def __init__(
        self,
        exe: Path,
        on_event: Callable[[str, dict], None],
        root: Path | None = None,
        system_provider: Callable[[], sysinfo.SystemInfo] | None = None,
        session_name: str = presentmon.SESSION_NAME,
    ):
        self.exe = exe
        self.session_name = session_name  # an extension records in its own ETW session
        self.on_event = on_event
        self.root = root or DEFAULT_ROOT
        self.system_provider = system_provider or (lambda: sysinfo.collect())
        self.state = "idle"  # idle | recording | halted | analyzing
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None
        self._log_file = None
        self._timer: threading.Timer | None = None
        self._started_at = 0.0
        self._duration = 0.0
        self._stop_method = ""
        self._ctx: dict = {}

    # --- control ---------------------------------------------------------------------------

    def toggle(self, settings: CaptureSettings) -> None:
        if self.state == "idle":
            self.start(settings)
        elif self.state == "recording":
            self.stop()

    @property
    def length_s(self) -> int | None:
        """Fixed length of the current recording, None when it's manual or not recording."""
        settings = self._ctx.get("settings") if self.state == "recording" else None
        return settings.length_s if settings else None

    def elapsed(self) -> float:
        return time.monotonic() - self._started_at if self.state == "recording" else 0.0

    def start(self, settings: CaptureSettings) -> None:
        with self._lock:
            if self.state != "idle":
                return
            fg = process.get_foreground_process()
            stamp = dt.datetime.now().astimezone()
            folder = self.root / stamp.strftime("%Y%m%d-%H%M%S")
            try:
                folder.mkdir(parents=True, exist_ok=True)
                csv_path = folder / "presentmon.csv"
                self._log_file = open(folder / "presentmon.log", "wb")  # noqa: SIM115
                cmd = presentmon.capture_command(
                    self.exe,
                    csv_path,
                    session_name=self.session_name,
                    extra=("--qpc_time",) if settings.marked else (),
                )
                self._proc = subprocess.Popen(
                    cmd,
                    stdout=self._log_file,
                    stderr=subprocess.STDOUT,
                    creationflags=_popen_flags(),
                )
            except OSError as e:
                self._close_log()
                self.on_event("error", {"message": f"Couldn't start PresentMon: {e}"})
                return
            self.state = "recording"
            self._started_at = time.monotonic()
            self._ctx = {
                "folder": folder,
                "csv": csv_path,
                "fg": fg,
                "settings": settings,
                "started": stamp.isoformat(timespec="seconds"),
            }
            if settings.length_s:
                self._timer = threading.Timer(settings.length_s, self.stop)
                self._timer.daemon = True
                self._timer.start()
        threading.Thread(target=self._watch_startup, daemon=True).start()
        self.on_event(
            "started",
            {
                "foreground": fg.name if fg else None,
                "length_s": settings.length_s,
                "folder": folder,
            },
        )

    def stop(self, window: Window | None = None, game_report: dict | None = None) -> None:
        """End the recording and analyze it. A marked recording can pass the window to keep and
        the game's own report on the same run (see _game_report). Also analyzes a halted one."""
        with self._lock:
            if self.state not in ("recording", "halted"):
                return
            halted = self.state == "halted"
            self.state = "analyzing"
            self._ctx["window"] = window
            self._ctx["game_report"] = game_report
            if self._timer:
                self._timer.cancel()
                self._timer = None
            duration = self._duration if halted else time.monotonic() - self._started_at
        self.on_event("stopping", {})
        threading.Thread(target=self._finish, args=(duration, halted), daemon=True).start()

    def halt(self) -> bool:
        """Stop PresentMon now and keep what it recorded for stop() to analyze later. An
        extension halts each run as it ends and analyzes them once the game has closed, so the
        analysis never takes CPU time from a run being measured. False if it wasn't recording."""
        with self._lock:
            if self.state != "recording":
                return False
            self.state = "halted"
            if self._timer:
                self._timer.cancel()
                self._timer = None
            self._duration = time.monotonic() - self._started_at
        self._stop_method = self._stop_presentmon()
        self._close_log()
        with self._lock:
            self._proc = None
        return True

    def cancel(self) -> None:
        """End the recording without analyzing it and delete its folder (a failed run)."""
        with self._lock:
            if self.state not in ("recording", "halted"):
                return
            halted = self.state == "halted"
            self.state = "analyzing"
            if self._timer:
                self._timer.cancel()
                self._timer = None
        try:
            if not halted:
                self._stop_presentmon()
            self._close_log()
            shutil.rmtree(self._ctx["folder"], ignore_errors=True)
        finally:
            with self._lock:
                self.state = "idle"
                self._proc = None
        self.on_event("cancelled", {})

    # --- workers ---------------------------------------------------------------------------

    def _watch_startup(self) -> None:
        """PresentMon exits right away when it lacks privileges; report that clearly."""
        time.sleep(2.0)
        proc = self._proc
        if self.state == "recording" and proc is not None and proc.poll() is not None:
            with self._lock:
                if self.state != "recording":
                    return
                self.state = "idle"
                if self._timer:
                    self._timer.cancel()
            self._close_log()
            text = presentmon.read_console_log(self._ctx["folder"] / "presentmon.log")
            self.on_event("error", {"message": "PresentMon stopped right away:\n" + text[-800:]})

    def _stop_presentmon(self) -> str:
        proc = self._proc
        try:
            subprocess.run(
                presentmon.terminate_command(self.exe, self.session_name),
                capture_output=True,
                timeout=30,
                check=False,
                creationflags=_popen_flags(),
            )
        except (OSError, subprocess.SubprocessError) as e:
            log.warning("terminate_existing_session failed: %s", e)
        if proc is None:
            return "not running"
        try:
            proc.wait(timeout=STOP_TIMEOUT_S)
            return "terminate_existing_session"
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
            return "killed (CSV may be incomplete)"

    def _finish(self, duration: float, halted: bool = False) -> None:
        stop_method = self._stop_method if halted else self._stop_presentmon()
        self._close_log()
        ctx = self._ctx
        try:
            result, folder = self._analyze(ctx, duration, stop_method)
            text = report.render(result)
            (folder / "report.md").write_text(text, encoding="utf-8")
            self.on_event("done", {"result": result, "folder": folder, "report": text})
        except Exception as e:  # report every failure to the user, never crash the thread
            log.exception("analysis failed")
            self.on_event("error", {"message": str(e)})
        finally:
            with self._lock:
                self.state = "idle"
                self._proc = None

    def _analyze(self, ctx: dict, duration: float, stop_method: str) -> tuple[dict, Path]:
        csv_path: Path = ctx["csv"]
        if not csv_path.is_file() or csv_path.stat().st_size == 0:
            raise CaptureError("PresentMon didn't write any data.")
        settings: CaptureSettings = ctx["settings"]
        window: Window | None = ctx.get("window")
        origin_s = _counter_to_ms(csv_path) if settings.marked else None
        if window is not None and origin_s is None:
            raise CaptureError(
                "PresentMon didn't record performance-counter times, so the marked part of "
                "the run can't be found."
            )
        # Two passes over the file: every process is only counted, and only the game's
        # frames are kept in memory (a long capture of all processes can be large).
        with open(csv_path, newline="", encoding="utf-8-sig", errors="replace") as f:
            cmap, rows = columns.iter_frames(f)
            if not cmap.has(*columns.REQUIRED_FOR["frame_stats"]):
                missing = ", ".join(cmap.missing(columns.REQUIRED_FOR["frame_stats"]))
                raise CaptureError(
                    f"This PresentMon CSV is missing columns Frametrace needs: {missing}"
                )
            presenters = process.summarize_presenters(rows)
        fg = ctx["fg"]
        target, reason = process.pick_target(
            presenters,
            fg.pid if fg else None,
            process_name=settings.process_name,
            exclude_pids={os.getpid()},
        )
        if target is None:
            seen = ", ".join(f"{p.name} ({p.frames})" for p in presenters[:5]) or "nothing"
            raise CaptureError(
                f"No game found: {reason}. Presenting processes: {seen}. "
                "Was the game in the foreground and rendering? Some anti-cheats block tracing."
            )
        with open(csv_path, newline="", encoding="utf-8-sig", errors="replace") as f:
            _, rows = columns.iter_frames(f)
            main = [
                r
                for r in rows
                if r.get("pid") == target.pid and r.get("swapchain") == target.main_swapchain
            ]
        sections: list[dict] | None = None
        span: tuple[float, float] | None = None
        game_report = _game_report(main, ctx.get("game_report"), origin_s)
        if window is not None and origin_s is not None:
            main, span, sections = _cut(main, window, origin_s, target.name)
            analysis = analyze.analyze(main, target.name, target.pid, skip_start_s=0)
        else:
            analysis = analyze.analyze(main, target.name, target.pid)
        meta = {
            "started": ctx["started"],
            "requested_s": settings.length_s,
            "recorded_s": round(duration, 1),
            "reason": reason,
            "foreground": fg.name if fg else None,
            "presentmon": presentmon.identify(self.exe),
            "csv_schema": cmap.schema.value,
            "stop_method": stop_method,
            "other_presenters": [p.name for p in presenters if p.pid != target.pid][:5],
        }
        if span is not None:  # where the marked part sits in presentmon.csv, in seconds
            meta["window_s"] = [round(span[0], 3), round(span[1], 3)]
            if sections:
                meta["measured_s"] = round(sum(x["end_s"] - x["start_s"] for x in sections), 3)
        if settings.origin:
            meta["extension"] = settings.origin[:80]
        info, found = identify_game(target, fg)
        result = report.build_result(
            analysis,
            self.system_provider(),
            meta,
            game=info,
            settings=found,
            goal={"key": settings.goal, "target_fps": settings.target_fps},
        )
        per_game = (result.get("system") or {}).get("tweaks")
        if isinstance(per_game, dict) and info.path:  # this game's own tweaks (tweaks.py)
            try:
                per_game.update(tweaks.game_states(info.path))
            except Exception:  # a bonus: never fail a capture over it
                log.exception("could not read the game's tweaks")
        if sections:
            result["sections"] = sections
        if game_report:
            result["game_report"] = game_report
        tag = (settings.benchmark or "").strip()[:80]
        if tag:  # the scene the user named before the run; the list keeps one base per tag
            result["user"] = {**(result.get("user") or {}), "benchmark": tag}

        folder: Path = ctx["folder"]
        named = folder.with_name(f"{folder.name}-{_safe(target.name.removesuffix('.exe'))}")
        try:
            folder.rename(named)
            folder = named
        except OSError:
            pass
        (folder / "result.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
        try:  # the scope view is a bonus: never fail a capture over it
            tr = trace.build(main, skip_start_s=analysis.skipped_start_s)
            if tr is not None:
                trace.save(tr, folder)
        except Exception:
            log.exception("could not save trace.json")
        return result, folder

    def _close_log(self) -> None:
        if self._log_file:
            try:
                self._log_file.close()
            except OSError:
                pass
            self._log_file = None


def _counter_to_ms(csv_path: Path) -> float | None:
    """Rewrite a --qpc_time CSV to milliseconds in place (columns.qpc_to_ms). Returns its first
    frame's counter value in seconds, None when it has no counter column."""
    tmp = csv_path.with_name(csv_path.name + ".tmp")
    hz = clock.frequency()
    origin = columns.qpc_to_ms(csv_path, tmp, hz)
    if origin is None:
        return None
    os.replace(tmp, csv_path)
    return origin / hz


def _cut(
    rows: list[dict], window: Window, origin_s: float, app: str
) -> tuple[list[dict], tuple[float, float], list[dict]]:
    """The frames that are measured, timed from the window's start; where the window sits in
    the CSV (seconds from its first frame); and each section's numbers.

    With sections, only the frames inside them are measured, joined end to end: what lies
    between two sections (a camera cut and its loading hitch, say) is left out, as the scene
    intends. Without sections, the whole window is measured."""
    start, end = window.start - origin_s, window.end - origin_s
    if end <= start:
        raise CaptureError("The marked part of the run ends before it starts.")
    spans = sorted(window.sections, key=lambda s: s.start)
    for a, b in pairwise(spans):
        if b.start < a.end:
            raise CaptureError(f"Sections {a.id} and {b.id} overlap.")
    if any(s.end <= s.start or s.start < window.start or s.end > window.end for s in spans):
        raise CaptureError("A section lies outside the marked part of the run.")
    timed = [
        {**r, "time_s": r["time_s"] - start}
        for r in rows
        if r.get("time_s") is not None and start <= r["time_s"] <= end
    ]
    if not spans:
        measured = timed
        sections: list[dict] = []
    else:
        rel = [(s.id, s.name, s.start - window.start, s.end - window.start) for s in spans]
        measured, offset = [], 0.0
        for _, _, a, b in rel:  # each section moved up against the one before it
            measured += [
                {**r, "time_s": r["time_s"] - a + offset} for r in timed if a <= r["time_s"] < b
            ]
            offset += b - a
        sections = analyze.section_stats(timed, rel)
    if len(measured) < 2:
        raise CaptureError(f"No frames of {app} between the run's start and end marks.")
    return measured, (start, end), sections


GAME_REPORT_ROWS = 64  # timings kept from a game's own report


def _game_report(rows: list[dict], report: dict | None, origin_s: float | None) -> dict | None:
    """A game's own report on the run (CS2's VProf summary, say), as an extension read it, and
    PresentMon's numbers over the same seconds, so the two can be compared like for like.

    report: "source" (what produced it), "span" ([start, end] on the capture clock: the seconds
    the game's report covers), numbers such as "avg_fps", "p1_fps", "frames", and "timings": a
    list of {"name": ..., <number fields>}. Kept: short strings, finite numbers, at most
    GAME_REPORT_ROWS timings; anything else is dropped. Without a span, or a span the recording
    doesn't cover, there is no PresentMon side."""
    if not isinstance(report, dict):
        return None

    def clean(d: dict) -> dict:
        out = {}
        for k, v in d.items():
            if not isinstance(k, str) or len(k) > 40 or k in ("span", "timings", "presentmon"):
                continue
            if isinstance(v, bool):
                continue
            if isinstance(v, (int, float)) and math.isfinite(v):
                out[k] = round(v, 4) if isinstance(v, float) else v
            elif isinstance(v, str) and len(v) <= 80:
                out[k] = v
        return out

    out = clean(report)
    timings = report.get("timings")
    if isinstance(timings, list):
        rows_out = [clean(t) for t in timings[:GAME_REPORT_ROWS] if isinstance(t, dict)]
        out["timings"] = [t for t in rows_out if isinstance(t.get("name"), str)]
    span = report.get("span")
    if (
        origin_s is not None
        and isinstance(span, (list, tuple))
        and len(span) == 2
        and all(isinstance(x, (int, float)) for x in span)
        and span[1] > span[0]
    ):
        a, b = span[0] - origin_s, span[1] - origin_s
        out["span_s"] = [round(a, 3), round(b, 3)]  # where it sits in presentmon.csv, seconds
        ft = sorted(
            r["ms_between_presents"]
            for r in rows
            if r.get("time_s") is not None
            and a <= r["time_s"] <= b
            and r.get("ms_between_presents")
            and r["ms_between_presents"] > 0
        )
        times = [r["time_s"] for r in rows if r.get("time_s") is not None]
        covered = bool(times) and min(times) <= a + 1.0 and max(times) >= b - 1.0
        if len(ft) >= 100:
            out["presentmon"] = {
                "frames": len(ft),
                "avg_fps": round(1000 / statistics.fmean(ft), 2),
                "p1_fps": round(1000 / analyze.quantile(ft, 0.99), 2),
                "covers_span": covered,  # False: the recording started late or ended early
            }
    return out if out else None


def identify_game(
    target: process.Presenter, fg
) -> tuple[game.GameInfo, gamesettings.GameSettings | None]:
    """Name, store entry and engine of the captured game, and its in-game settings."""
    same = fg is not None and fg.pid == target.pid
    path = process.image_path(target.pid) or (fg.exe if same else None)
    info = game.identify(target.name, path, fg.window_title if same else None)
    return info, gamesettings.read(info)


def captures_signature(root: Path | None = None) -> tuple:
    """What changes when a capture is saved, removed or its result.json rewritten (a label, a
    bundle): every folder with its result.json's change time. Cheap enough to check every few
    seconds, so runs another process saved (an extension run from the command line) show up."""
    root = root or DEFAULT_ROOT
    out = []
    try:
        with os.scandir(root) as it:
            for entry in it:
                if not entry.is_dir():
                    continue
                try:
                    st = os.stat(os.path.join(entry.path, "result.json"))
                except OSError:
                    continue
                out.append((entry.name, st.st_mtime_ns, st.st_size))
    except OSError:
        return ()
    return tuple(sorted(out))


def list_captures(root: Path | None = None) -> list[tuple[Path, dict]]:
    """Saved captures, newest first."""
    root = root or DEFAULT_ROOT
    out = []
    if not root.is_dir():
        return out
    for folder in sorted(root.iterdir(), reverse=True):
        f = folder / "result.json"
        if f.is_file():
            try:
                out.append((folder, json.loads(f.read_text(encoding="utf-8"))))
            except (OSError, ValueError):
                continue
    return out


# --- organizing saved captures ----------------------------------------------------------------


def save_user(folder: Path, **fields: str | None) -> dict:
    """Set the user's label or group on a saved capture; None or "" clears a field.

    Kept in result.json under "user", so it travels with the folder and the report and
    comparison can show it. Written to a temporary file first, so a crash can't truncate
    the result.
    """
    path = folder / "result.json"
    result = json.loads(path.read_text(encoding="utf-8"))
    user = dict(result.get("user") or {})
    for key, value in fields.items():
        value = (value or "").strip()
        if value:
            user[key] = value[:80]
        else:
            user.pop(key, None)
    result["user"] = user
    tmp = path.with_name("result.json.tmp")
    tmp.write_text(json.dumps(result, indent=1), encoding="utf-8")
    os.replace(tmp, path)
    return result


def _recycle(path: Path) -> bool:
    """Move a folder to the Windows Recycle Bin. False when that isn't possible."""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", wintypes.HWND),
            ("wFunc", wintypes.UINT),
            ("pFrom", wintypes.LPCWSTR),
            ("pTo", wintypes.LPCWSTR),
            ("fFlags", ctypes.c_ushort),
            ("fAnyOperationsAborted", wintypes.BOOL),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", wintypes.LPCWSTR),
        ]

    FO_DELETE = 3
    FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI = 0x4, 0x10, 0x40, 0x400
    op = SHFILEOPSTRUCTW(
        wFunc=FO_DELETE,
        pFrom=str(path) + "\0",  # a double-null-terminated list
        fFlags=FOF_SILENT | FOF_NOCONFIRMATION | FOF_ALLOWUNDO | FOF_NOERRORUI,
    )
    ok = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0
    return ok and not op.fAnyOperationsAborted and not path.exists()


def delete_capture(folder: Path, root: Path | None = None) -> str:
    """Delete one saved capture folder. Returns "recycled" or "deleted".

    Only a folder directly inside the captures root that holds a result.json: nothing
    else on the disk can be removed this way. On Windows it goes to the Recycle Bin.
    """
    root = (root or DEFAULT_ROOT).resolve()
    folder = folder.resolve()
    if folder.parent != root or not (folder / "result.json").is_file():
        raise CaptureError(f"Not a Frametrace capture folder: {folder}")
    if _recycle(folder):
        return "recycled"
    shutil.rmtree(folder)
    return "deleted"


def beep(kind: str) -> None:
    """Audible start/stop cue, since the window isn't visible during a game."""
    if os.name != "nt":
        return
    import winsound

    tones = {
        "start": [(880, 90), (1320, 120)],
        "stop": [(1320, 90), (880, 120)],
        "error": [(300, 300)],
    }

    def play() -> None:
        for freq, ms in tones.get(kind, []):
            winsound.Beep(freq, ms)

    threading.Thread(target=play, daemon=True).start()
