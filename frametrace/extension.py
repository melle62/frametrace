"""Extensions: add-ons that run Frametrace for one purpose, each from its own repo.

An extension is a folder with a manifest (frametrace-extension.json) and a Python package whose
__init__.py has run(host, argv) -> int. It imports nothing from Frametrace but this module: what
it may do is the Host it's given, so the manifest's access line can say exactly what it touches.
Installed extensions live in %APPDATA%\\Frametrace\\extensions\\<id>, their state (backups, their
own settings) in %APPDATA%\\Frametrace\\extension-data\\<id>.

The Host, API version 1:

    processes   running(name), wait_for(name), close(name): a normal window close, never the
                game's memory, never a forced kill; foreground(): which program is in front
    Steam       steam_root(), steam_app_dir(appid), steam_launch(appid, args)
    files       backup(path), edit_keyvalues(path, changes), restore(): a file is backed up before
                it's changed and put back when the run ends, or on the next run after a crash
    logs        tail(path): a log's new lines, each stamped on the capture clock
    captures    capture(process, benchmark): start(), stop(), finish(Window, game_report),
                discard()
    runs        bundle(folders, label), save_user(folders, **fields)
    progress    say(text), stopping, sleep(seconds), check()

An extension may also have preview(look, argv) -> lines: the window shows them under its options
before a run (a plan and how long it takes) and redraws them as the options change. look is a
Lookups (steam_root, steam_app_dir): it finds and reads, never changes anything.

Nothing here is game-specific: game knowledge lives in the extension.
"""

from __future__ import annotations

import csv
import fnmatch
import hashlib
import importlib.util
import io
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

from frametrace import __version__, capture, clock, game, goals, presentmon, process
from frametrace.capture import Section, Window

__all__ = [
    "API_VERSION",
    "ExtensionError",
    "Host",
    "Line",
    "LogTail",
    "Manifest",
    "Section",
    "Stopped",
    "Window",
]

log = logging.getLogger(__name__)

API_VERSION = 1
MANIFEST = "frametrace-extension.json"
APP_DIR = Path(os.environ.get("APPDATA", Path.home())) / "Frametrace"
ROOT = APP_DIR / "extensions"
DATA_ROOT = APP_DIR / "extension-data"
SESSION_NAME = "Frametrace-extension"  # its own ETW session: the window's hotkey can't stop it
USER_FIELDS = frozenset({"label", "bundle", "benchmark", "baseline", "group"})
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,39}$")
_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


class ExtensionError(RuntimeError):
    pass


class Stopped(Exception):
    """The user stopped the run (Ctrl+C, or Stop in the window)."""


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(p) for p in re.findall(r"\d+", text)[:3])


@dataclass
class Manifest:
    """frametrace-extension.json. access says in one line what the extension touches; it is
    shown before install and checked in review (it doubles as the anti-cheat label)."""

    id: str
    name: str
    version: str
    purpose: str
    access: str
    games: list[str] = field(default_factory=list)  # process names, e.g. ["cs2.exe"]
    author: str = ""
    repo: str = ""
    license: str = ""  # empty while extensions are free
    min_frametrace: str = ""
    api: int = API_VERSION
    options: list[dict] = field(default_factory=list)  # what the window asks before a run

    @classmethod
    def read(cls, folder: Path) -> Manifest:
        path = folder / MANIFEST
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise ExtensionError(f"No readable {MANIFEST} in {folder}: {e}") from None
        if not isinstance(data, dict):
            raise ExtensionError(f"{path} isn't a JSON object")
        missing = [k for k in ("id", "name", "version", "purpose", "access") if not data.get(k)]
        if missing:
            raise ExtensionError(f"{path} is missing {', '.join(missing)}")
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        m = cls(**known)
        if not _ID.match(m.id):
            raise ExtensionError(f"Extension id {m.id!r}: use 2-40 of a-z, 0-9 and -")
        if not isinstance(m.games, list) or not all(isinstance(g, str) for g in m.games):
            raise ExtensionError(f"{path}: games is a list of process names")
        try:
            api = int(m.api)
        except (TypeError, ValueError):
            raise ExtensionError(f"{path}: api is a whole number") from None
        if api > API_VERSION:
            raise ExtensionError(
                f"{m.name} needs extension API {m.api}; this Frametrace has {API_VERSION}"
            )
        if m.min_frametrace and _version(__version__) < _version(m.min_frametrace):
            raise ExtensionError(f"{m.name} needs Frametrace {m.min_frametrace} or later")
        m.options = _options(m.options, path)
        return m


OPTION_KINDS = ("int", "choice", "multi", "text", "flag")


def _options(raw, path: Path) -> list[dict]:
    """A manifest's "options": the fields the window shows before a run, each turned into
    command-line arguments for run(host, argv) (argv_for). Each one: "arg" (an option such as
    "--runs"), "label", "kind" (int, choice, multi, text or flag), "default", and for int
    "min"/"max", for choice and multi "choices": [{"label": ..., "value": "1" or null (left
    out; choice only)}], an optional "help". multi picks several of its choices (argv:
    "--aa 2,4"); its default is a list of values. Any option may name a "group": the window
    draws each group under the row with its own heading, its options in a grid, or as a table
    when they name a "row" and a "column" (one setting per row, say, with a column for each of
    its fields). A choice with "add" ({"label", "title", "prompt"}, all optional texts) is a
    list the user adds to: the window shows an Add button that asks for one line of text, and
    the extension's add_choice(look, arg, text) turns it into a choice (add_choice)."""
    if raw in (None, []):
        return []
    if not isinstance(raw, list):
        raise ExtensionError(f"{path}: options is a list")
    out = []
    for o in raw:
        if not isinstance(o, dict):
            raise ExtensionError(f"{path}: each option is an object")
        arg, kind = o.get("arg"), o.get("kind")
        if not isinstance(arg, str) or not re.fullmatch(r"--[a-z0-9][a-z0-9-]*", arg):
            raise ExtensionError(f"{path}: option arg {arg!r} is like --runs")
        if kind not in OPTION_KINDS:
            raise ExtensionError(f"{path}: option {arg} kind is one of {', '.join(OPTION_KINDS)}")
        if not isinstance(o.get("label"), str) or not o["label"]:
            raise ExtensionError(f"{path}: option {arg} needs a label")
        if "group" in o and (not isinstance(o["group"], str) or not o["group"]):
            raise ExtensionError(f"{path}: option {arg} group is a heading")
        cell = [k for k in ("row", "column") if k in o]
        if cell and (
            len(cell) < 2 or "group" not in o
            or not all(isinstance(o[k], str) and o[k] for k in cell)
        ):  # fmt: skip
            raise ExtensionError(f"{path}: option {arg} names a row and a column, in a group")
        if kind in ("choice", "multi"):
            choices = o.get("choices")
            if not isinstance(choices, list) or not choices or not all(
                isinstance(c, dict) and isinstance(c.get("label"), str)
                and (c.get("value") is None or isinstance(c.get("value"), str))
                for c in choices
            ):  # fmt: skip
                raise ExtensionError(f"{path}: option {arg} needs choices with a label and value")
        if "add" in o:
            add = o["add"]
            if kind != "choice" or not isinstance(add, dict) or not all(
                isinstance(add.get(k, ""), str) for k in ("label", "title", "prompt")
            ):  # fmt: skip
                raise ExtensionError(
                    f"{path}: option {arg} add is an object of texts, on a choice option"
                )
        if kind == "multi":
            values = [c.get("value") for c in o["choices"]]
            if not all(isinstance(v, str) and v and "," not in v for v in values):
                raise ExtensionError(f"{path}: option {arg}'s values are words without commas")
            default = o.get("default")
            if default is not None and (
                not isinstance(default, list) or not all(v in values for v in default)
            ):
                raise ExtensionError(f"{path}: option {arg} default is a list of its values")
        if kind == "int":
            for k in ("default", "min", "max"):
                if o.get(k) is not None and (isinstance(o[k], bool) or not isinstance(o[k], int)):
                    raise ExtensionError(f"{path}: option {arg} {k} is a whole number")
        out.append(dict(o))
    return out


def argv_for(
    options: list[dict], values: dict[str, object], added: dict[str, list[dict]] | None = None
) -> list[str]:
    """The arguments for run(host, argv) from the window's fields: values by "arg", the option's
    default where there's none. An int is kept within min and max; a multi's picks are joined
    with commas in its choices' order; a choice whose value is null, a multi with nothing picked,
    an empty text and a flag that's off are left out. added: the choices the user added to each
    option with "add", by arg; when given, such an option's value must be one of its choices or
    of those, or its default is used (a choice the user has removed since)."""
    argv: list[str] = []
    for o in options:
        arg, kind = o["arg"], o["kind"]
        v = values.get(arg, o.get("default"))
        if kind == "choice" and o.get("add") is not None and added is not None:
            known = {c.get("value") for c in [*o["choices"], *added.get(arg, [])]}
            if v not in known:
                v = o.get("default")
        if kind == "int":
            try:
                n = int(v)  # type: ignore[arg-type]
            except (TypeError, ValueError):
                n = o.get("default")
                if n is None:
                    continue
            n = max(o.get("min", n), min(o.get("max", n), n))
            argv += [arg, str(n)]
        elif kind == "choice":
            if v is not None and v != "":
                argv += [arg, str(v)]
        elif kind == "multi":
            picked = set(v) if isinstance(v, (list, tuple)) else set()
            chosen = [c["value"] for c in o["choices"] if c["value"] in picked]
            if chosen:
                argv += [arg, ",".join(chosen)]
        elif kind == "text":
            text = str(v or "").strip()
            if text:
                argv += [arg, text]
        elif v:  # flag
            argv.append(arg)
    return argv


@dataclass
class Installed:
    folder: Path
    manifest: Manifest


# --- install, list, load ----------------------------------------------------------------------


def discover(root: Path | None = None) -> list[Installed]:
    """The installed extensions, by id. One that can't be read is left out (and logged)."""
    root = root or ROOT
    out = []
    if not root.is_dir():
        return out
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        try:
            out.append(Installed(folder, Manifest.read(folder)))
        except ExtensionError as e:
            log.warning("skipped extension: %s", e)
    return out


def find(ext_id: str, root: Path | None = None) -> Installed:
    for inst in discover(root):
        if inst.manifest.id == ext_id:
            return inst
    raise ExtensionError(f"No extension {ext_id!r} installed. `ext list` shows what is.")


COPY_IGNORE = (".git", "__pycache__", "*.pyc")  # what install leaves out of the copy


def _copied(name: str) -> bool:
    return not any(fnmatch.fnmatch(name, pat) for pat in COPY_IGNORE)


def content_hash(folder: Path) -> str:
    """SHA-256 of what install copies from a folder: every file's path (with /) and its own
    SHA-256, in path order. The Market's index lists it for each official extension, so a
    download is checked whatever form GitHub zips it in. Line ends count as LF: a clone on
    Windows (Git's autocrlf) hashes the same as GitHub's zip."""
    folder = Path(folder)
    files = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if _copied(d))
        for name in filenames:
            if _copied(name):
                path = Path(dirpath) / name
                files.append((path.relative_to(folder).as_posix(), path))
    h = hashlib.sha256()
    for rel, path in sorted(files):
        data = path.read_bytes().replace(b"\r\n", b"\n")
        h.update(rel.encode("utf-8") + b"\0" + hashlib.sha256(data).digest())
    return h.hexdigest()


def install(source: Path, root: Path | None = None) -> Manifest:
    """Copy an extension's folder (a clone of its repo) into the extensions folder, replacing
    an older copy. Its data folder is kept."""
    source = source.resolve()
    manifest = Manifest.read(source)
    if not (source / "__init__.py").is_file():
        raise ExtensionError(f"{source} has no __init__.py with run(host, argv)")
    dest = (root or ROOT) / manifest.id
    tmp = dest.with_name(dest.name + ".installing")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(source, tmp, ignore=shutil.ignore_patterns(*COPY_IGNORE))
    if dest.exists():
        shutil.rmtree(dest)
    os.replace(tmp, dest)
    return manifest


def remove(ext_id: str, root: Path | None = None, data_root: Path | None = None) -> list[Path]:
    """Uninstall an extension: put back any file it left backed up, then delete its folder and
    its data. Returns the files put back."""
    inst = find(ext_id, root)
    host = Host(inst.manifest, data_root=data_root, say=lambda _t: None)
    restored = host.restore()
    shutil.rmtree(inst.folder)
    shutil.rmtree(host.data_dir, ignore_errors=True)
    return restored


def load(inst: Installed) -> ModuleType:
    """Import an installed extension as the package frametrace_ext_<id>."""
    name = "frametrace_ext_" + inst.manifest.id.replace("-", "_")
    spec = importlib.util.spec_from_file_location(
        name, inst.folder / "__init__.py", submodule_search_locations=[str(inst.folder)]
    )
    if spec is None or spec.loader is None:
        raise ExtensionError(f"Can't import {inst.folder}")
    module = importlib.util.module_from_spec(spec)
    for old in [k for k in sys.modules if k == name or k.startswith(name + ".")]:
        del sys.modules[old]  # an update in the Market: its modules load afresh, never stale
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except Exception as e:
        sys.modules.pop(name, None)
        raise ExtensionError(f"{inst.manifest.name} failed to load: {e}") from e
    if not callable(getattr(module, "run", None)):
        raise ExtensionError(f"{inst.manifest.name} has no run(host, argv)")
    return module


PREVIEW_LINES = 12  # the most lines a preview shows
_previews: dict[Path, tuple[tuple, ModuleType]] = {}


def _preview_module(inst: Installed) -> ModuleType:
    """The extension's module for the window's own calls (preview, add_choice): kept, and loaded
    again when its version or __init__.py changes."""
    folder = inst.folder
    try:
        stamp = (inst.manifest.version, (folder / "__init__.py").stat().st_mtime_ns)
    except OSError:
        stamp = (inst.manifest.version, 0)
    cached = _previews.get(folder)
    if cached is None or cached[0] != stamp:
        cached = (stamp, load(inst))
        _previews[folder] = cached
    return cached[1]


def preview(inst: Installed, argv: list[str]) -> list[str] | None:
    """What the extension would do with these arguments, from its optional
    preview(look, argv): lines the window shows under its options and redraws as they change (a
    plan, its order and how long it takes). None when it has none. look is a Lookups: it may
    find files and read them, never change anything. The window calls it on the thread that
    draws it, so it must be quick. Errors are the caller's to show."""
    fn = getattr(_preview_module(inst), "preview", None)
    if not callable(fn):
        return None
    out = fn(Lookups(), list(argv))
    lines = [out] if isinstance(out, str) else list(out or [])
    return [str(line)[:300] for line in lines[:PREVIEW_LINES]]


CHOICE_CHARS = 200  # the longest label or value add_choice may give


def add_choice(inst: Installed, arg: str, text: str) -> dict:
    """A choice the user adds to an option with "add": {"label": ..., "value": ...}, from the
    one line of text the window asked for. The extension's optional add_choice(look, arg, text)
    reads it (a Workshop ID and a map name, say) and returns the choice, or a string that says
    what's wrong with the text, raised here as ExtensionError for the window to show. Without
    add_choice the text is both label and value. Like preview(), it runs on the window's
    thread: quick, and it may look things up (look: a Lookups), never change anything."""
    text = " ".join(str(text or "").split())
    if not text:
        raise ExtensionError("Type something to add first.")
    fn = getattr(_preview_module(inst), "add_choice", None)
    if not callable(fn):
        out: object = {"label": text, "value": text}
    else:
        out = fn(Lookups(), arg, text)
    if isinstance(out, str):
        raise ExtensionError(out)
    if not isinstance(out, dict) or not all(
        isinstance(out.get(k), str) and out[k].strip() and len(out[k]) <= CHOICE_CHARS
        for k in ("label", "value")
    ):  # fmt: skip
        raise ExtensionError(f"{inst.manifest.name} gave no choice for that.")
    return {"label": out["label"].strip(), "value": out["value"].strip()}


def with_choice(option: dict, added: list[dict], choice: dict) -> list[dict]:
    """The user's choices for an option with "add" once choice is added: last in the list, or
    left out when it is one of the manifest's own. A label already in the list for another value
    is refused (ExtensionError): the window's list picks by label."""
    own = option.get("choices") or []
    kept = [c for c in added if c.get("value") != choice["value"]]
    label, value = choice["label"], choice["value"]
    if any(c.get("label") == label and c.get("value") != value for c in [*own, *kept]):
        raise ExtensionError(f"{label} is in the list already.")
    if any(c.get("value") == value for c in own):
        return kept
    return [*kept, choice]


def run(ext_id: str, argv: list[str], say: Callable[[str], None] = print, **host_args) -> int:
    """Run an installed extension to the end. Files it backed up are put back afterwards, and
    before it starts if an earlier run stopped without doing so. Windows doesn't sleep or turn
    the display off while it runs (process.keep_awake): extensions run unattended. host_args go
    to Host: the window passes stopping (an Event it sets for Stop) and its captures_root."""
    inst = find(ext_id, host_args.pop("root", None))
    module = load(inst)
    host = Host(inst.manifest, say=say, **host_args)
    if restored := host.restore():
        say(f"Put back {len(restored)} file(s) an earlier run left changed.")
    try:
        with process.keep_awake():
            return int(module.run(host, list(argv)) or 0)
    except (Stopped, KeyboardInterrupt):
        host.stopping.set()
        say("Stopped.")
        return 130
    finally:
        host.discard_open()  # a recording left running (an error, Ctrl+C) is stopped, unsaved
        host.restore()


# --- the host ---------------------------------------------------------------------------------


@dataclass
class Line:
    t: float  # clock.now() when the line was read: the capture clock
    text: str


class LogTail:
    """The lines a program adds to a log file from now on, each stamped on the capture clock
    when it's read. Follows the file when the program truncates or recreates it."""

    POLL_S = 0.01

    def __init__(self, path: Path, stopping: threading.Event | None = None):
        self.path = path
        self.stopping = stopping or threading.Event()
        st = self._stat()
        self._pos = st.st_size if st else 0
        self._ident = self._identity(st)
        self._partial = b""
        self._queue: list[Line] = []

    def _stat(self):
        try:
            return os.stat(self.path)
        except OSError:
            return None

    @staticmethod
    def _identity(st) -> tuple[int, int] | None:
        return (st.st_dev, st.st_ino) if st and st.st_ino else None

    def poll(self) -> list[Line]:
        """Read what's new. Opens the file only for the read, so the program can always
        truncate or replace it."""
        st = self._stat()
        if st is None:  # deleted: whatever file appears next is read from the top
            self._pos, self._partial, self._ident = 0, b"", None
            return []
        ident = self._identity(st)
        if st.st_size < self._pos or (ident and self._ident and ident != self._ident):
            self._pos, self._partial = 0, b""  # truncated or recreated: read it from the top
        self._ident = ident or self._ident
        if st.st_size == self._pos:
            return []
        try:
            with open(self.path, "rb") as f:
                f.seek(self._pos)
                data = f.read(st.st_size - self._pos)
        except OSError:
            return []
        now = clock.now()
        self._pos += len(data)
        chunks = (self._partial + data).split(b"\n")
        self._partial = chunks.pop()
        return [Line(now, c.decode("utf-8", errors="replace").rstrip("\r")) for c in chunks]

    def next_line(self, timeout: float) -> Line | None:
        """The next new line, or None after timeout seconds without one."""
        deadline = time.monotonic() + timeout
        while not self._queue:
            if self.stopping.is_set():
                raise Stopped
            self._queue.extend(self.poll())
            if self._queue:
                break
            if time.monotonic() >= deadline:
                return None
            time.sleep(self.POLL_S)
        return self._queue.pop(0)


class Capture:
    """One marked recording: start() when the scene begins, finish(window) when it ends. A run
    that goes on in the same game can stop() each recording as it ends and finish() them all once
    the game has closed, so no analysis takes CPU time from a run being measured."""

    def __init__(self, host: Host, process_name: str, benchmark: str | None):
        self.host = host
        self.process_name = process_name
        self.benchmark = benchmark
        self._event = threading.Event()
        self._outcome: tuple[str, dict] | None = None
        self._rec = capture.Recorder(
            host.presentmon_exe(),
            self._on_event,
            root=host.captures_root,
            session_name=SESSION_NAME,
        )

    def _on_event(self, kind: str, payload: dict) -> None:
        if kind in ("done", "error", "cancelled"):
            self._outcome = (kind, payload)
            self._event.set()

    def start(self) -> None:
        goal, target = self.host.goal()
        self._event.clear()
        self._outcome = None
        self._rec.start(
            capture.CaptureSettings(
                length_s=None,
                process_name=self.process_name,
                goal=goal,
                target_fps=target,
                benchmark=self.benchmark,
                marked=True,
                origin=f"{self.host.manifest.id} {self.host.manifest.version}",
            )
        )
        if self._outcome and self._outcome[0] == "error":
            raise ExtensionError(self._outcome[1]["message"])
        if self._rec.state != "recording":
            raise ExtensionError("The recording didn't start.")

    @property
    def recording(self) -> bool:
        return self._rec.state == "recording"

    @property
    def stopped(self) -> bool:
        """Stopped and waiting for finish()."""
        return self._rec.state == "halted"

    def stop(self) -> None:
        """Stop recording now; finish() analyzes it later. Stopping is quick (PresentMon ends and
        writes its file), so the next recording can start right after."""
        if self._outcome and self._outcome[0] == "error":  # PresentMon stopped on its own
            raise ExtensionError(self._outcome[1]["message"])
        if not self._rec.halt():
            raise ExtensionError("Nothing was recording.")

    def finish(
        self, window: Window, game_report: dict | None = None, timeout: float = 180
    ) -> tuple[Path, dict]:
        """Stop if still recording, keep the frames inside window and analyze them. Returns the
        saved capture's folder and result.

        game_report: the game's own report on the run, as the extension read it (see
        docs/extensions.md), saved as result.json "game_report" with PresentMon's numbers over
        the seconds it covers."""
        if self._outcome and self._outcome[0] == "error":  # PresentMon stopped on its own
            raise ExtensionError(self._outcome[1]["message"])
        self._rec.stop(window, game_report)
        if not self._event.wait(timeout) or self._outcome is None:
            raise ExtensionError("The capture's analysis didn't finish.")
        kind, payload = self._outcome
        if kind != "done":
            raise ExtensionError(payload.get("message") or "The capture failed.")
        return payload["folder"], payload["result"]

    def discard(self) -> None:
        """Stop without saving (a run that went wrong). Safe to call at any point."""
        self._rec.cancel()


class Lookups:
    """What an extension may look up without a run: what its preview(look, argv) gets. Host has
    the same methods."""

    def steam_root(self) -> Path | None:
        return game.steam_root()

    def steam_app_dir(self, appid: str) -> Path | None:
        return game.steam_app_dir(str(appid))


class Host(Lookups):
    """What an extension may do. One per run; see the module docstring for the list."""

    def __init__(
        self,
        manifest: Manifest,
        *,
        say: Callable[[str], None] = print,
        data_root: Path | None = None,
        captures_root: Path | None = None,
        presentmon_path: str | None = None,
        stopping: threading.Event | None = None,
    ):
        self.manifest = manifest
        self.data_dir = (data_root or DATA_ROOT) / manifest.id
        self.captures_root = captures_root or capture.DEFAULT_ROOT
        self.stopping = stopping or threading.Event()
        self._say = say
        self._presentmon_path = presentmon_path
        self._lock = threading.Lock()
        self._captures: list[Capture] = []

    # --- progress ---

    def say(self, text: str) -> None:
        self._say(text)

    def check(self) -> None:
        """Raise Stopped if the user stopped the run."""
        if self.stopping.is_set():
            raise Stopped

    def sleep(self, seconds: float) -> None:
        """Wait, unless the user stops the run (then raise Stopped)."""
        if self.stopping.wait(seconds):
            raise Stopped

    def clock(self) -> float:
        """Now on the capture clock (the performance counter PresentMon stamps frames with)."""
        return clock.now()

    # --- processes ---

    def running(self, name: str) -> list[int]:
        """Process ids of running processes with this image name."""
        if os.name != "nt":
            return []
        return _pids(_quiet(["tasklist", "/FO", "CSV", "/NH", "/FI", f"IMAGENAME eq {name}"]), name)

    def wait_for(self, name: str, timeout: float, running: bool = True) -> bool:
        """Wait until a process is running (or, with running=False, gone)."""
        deadline = time.monotonic() + timeout
        while bool(self.running(name)) != running:
            if time.monotonic() >= deadline:
                return False
            self.sleep(0.5)
        return True

    def close(self, name: str, timeout: float = 60) -> bool:
        """Close a program the way its window's close button does (taskkill without /F), and
        wait until it's gone. False when it's still running after timeout seconds. Clean-up
        work, so it finishes even after the user stopped the run."""
        if not self.running(name):
            return True
        if os.name == "nt":
            _quiet(["taskkill", "/IM", name])
        deadline = time.monotonic() + timeout
        while self.running(name):
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.5)
        return True

    def foreground(self) -> str | None:
        """Image name of the program whose window is in front (cs2.exe, say), or None when
        that can't be told. Many games slow themselves down when they aren't the active window,
        so a run can check that its game stayed in front."""
        fg = process.get_foreground_process()
        return fg.name if fg else None

    def focus(self, name: str) -> bool:
        """Bring a running program's window to the front, as a click on it in the taskbar does
        (restored if minimized). True when it is in front afterwards. A game Steam starts opens
        behind the window you were in, and many games slow down in the background. No key press
        or message goes to the program."""
        return process.bring_to_front(self.running(name))

    # --- Steam ---

    def steam_launch(self, appid: str, args: list[str]) -> None:
        """Start a Steam game with launch options added for this start only (steam -applaunch).
        The user's own launch options still apply."""
        root = self.steam_root()
        exe = root / "steam.exe" if root else None
        if exe is None or not exe.is_file():
            raise ExtensionError("Steam isn't installed (or its folder isn't in the registry).")
        if not all(isinstance(a, str) for a in args):
            raise ExtensionError("Launch options are strings")
        subprocess.Popen(
            [str(exe), "-applaunch", str(appid), *args],
            creationflags=_NO_WINDOW,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    # --- files ---

    @property
    def _journal(self) -> Path:
        return self.data_dir / "backups.json"

    def _backups(self) -> list[dict]:
        try:
            return json.loads(self._journal.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []

    def _write_journal(self, entries: list[dict]) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        tmp = self._journal.with_name("backups.json.tmp")
        tmp.write_text(json.dumps(entries, indent=1), encoding="utf-8")
        os.replace(tmp, self._journal)

    def backup(self, path: Path) -> None:
        """Keep a copy of a file before changing it. restore() puts it back; so does the next
        run if this one never ends (a crash, a power cut). A second backup of the same file
        keeps the first copy."""
        path = Path(path).resolve()
        with self._lock:
            entries = self._backups()
            if any(e["path"] == str(path) for e in entries):
                return
            folder = self.data_dir / "backups"
            folder.mkdir(parents=True, exist_ok=True)
            copy = folder / f"{len(entries)}-{path.name}"
            existed = path.is_file()
            if existed:
                shutil.copy2(path, copy)
            entries.append({"path": str(path), "copy": str(copy), "existed": existed})
            self._write_journal(entries)

    def backed_up(self, path: Path) -> bool:
        return any(e["path"] == str(Path(path).resolve()) for e in self._backups())

    def restore(self) -> list[Path]:
        """Put every backed-up file back as it was. Returns the files put back."""
        with self._lock:
            entries = self._backups()
            done = []
            for e in entries:
                path, copy = Path(e["path"]), Path(e["copy"])
                try:
                    if e.get("existed", True) and copy.is_file():
                        tmp = path.with_name(path.name + ".frametrace-restore")
                        shutil.copy2(copy, tmp)
                        os.replace(tmp, path)
                    elif not e.get("existed", True) and path.is_file():
                        path.unlink()  # the extension created it
                    done.append(path)
                except OSError as err:
                    log.warning("couldn't restore %s: %s", path, err)
            if entries:
                failed = [e for e in entries if Path(e["path"]) not in done]
                self._write_journal(failed)
                if not failed:
                    shutil.rmtree(self.data_dir / "backups", ignore_errors=True)
            return done

    def edit_keyvalues(self, path: Path, changes: dict[str, str]) -> None:
        """Set keys in a Valve KeyValues file (a Source 2 video config) while its program is
        closed. The file must be backed up first."""
        path = Path(path)
        if not self.backed_up(path):
            raise ExtensionError(f"Back up {path.name} before changing it")
        raw = path.read_bytes()
        text = raw.decode("utf-8", errors="surrogateescape")
        new = game.edit_keyvalues(text, {str(k): str(v) for k, v in changes.items()})
        tmp = path.with_name(path.name + ".frametrace-tmp")
        tmp.write_bytes(new.encode("utf-8", errors="surrogateescape"))
        os.replace(tmp, path)

    # --- logs ---

    def tail(self, path: Path) -> LogTail:
        """Follow a log file from its current end (create it before the program starts)."""
        return LogTail(Path(path), self.stopping)

    # --- captures and runs ---

    def presentmon_exe(self) -> Path:
        exe = presentmon.find_presentmon(self._presentmon_path)
        ok, why = presentmon.can_trace()
        if not ok and os.name == "nt":
            raise ExtensionError(f"PresentMon can't record: {why}")
        return exe

    def goal(self) -> tuple[str, int | None]:
        """The goal the window is set to: the report written for each run asks for it."""
        try:
            data = json.loads((APP_DIR / "settings.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        key = data.get("goal") if data.get("goal") in goals.GOALS else goals.DEFAULT_GOAL
        target = str(data.get("target_fps") or "")
        return key, int(target) if target.isdigit() else None

    def capture(self, process_name: str, benchmark: str | None = None) -> Capture:
        """A marked recording of one game. benchmark tags the runs with their scene, so the
        captures list gives them their own base."""
        cap = Capture(self, process_name, benchmark)
        self._captures.append(cap)
        return cap

    def discard_open(self) -> None:
        """Stop every recording of this run that is still going, without saving it. run()
        calls it when the extension returns or fails, so PresentMon never outlives the run."""
        for cap in self._captures:
            if cap.recording:
                try:
                    cap.discard()
                except Exception:
                    log.exception("couldn't stop a recording")

    def save_user(self, folders: list[Path], **fields: str | None) -> None:
        """Set the user fields the captures list reads (label, bundle, benchmark, baseline,
        group) on saved runs."""
        bad = set(fields) - USER_FIELDS
        if bad:
            raise ExtensionError(f"Not a user field: {', '.join(sorted(bad))}")
        for folder in folders:
            capture.save_user(Path(folder), **fields)

    def bundle(self, folders: list[Path], label: str | None = None) -> str:
        """Put runs in one bundle, as dragging them together in the list does. The bundle's id
        is its oldest run's folder name. Returns it."""
        if not folders:
            raise ExtensionError("No runs to bundle")
        ordered = sorted(folders, key=lambda f: Path(f).name)
        bundle_id = Path(ordered[0]).name
        self.save_user(ordered, bundle=bundle_id, label=label)
        return bundle_id


def _quiet(cmd: list[str]) -> str:
    """A Windows command's output. It comes in the console's code page, not UTF-8 (tasklist
    groups digits with byte 0xFF on a Swedish locale), so what can't be read becomes U+FFFD
    instead of failing: the parts read here are ASCII."""
    try:
        return (
            subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=30,
                check=False,
                creationflags=_NO_WINDOW,
            ).stdout
            or ""
        )
    except (OSError, subprocess.SubprocessError) as e:
        log.warning("%s failed: %s", cmd[0], e)
        return ""


def _pids(tasklist_csv: str, name: str) -> list[int]:
    """Process ids from `tasklist /FO CSV /NH` output for one image name."""
    pids = []
    for row in csv.reader(io.StringIO(tasklist_csv)):
        if len(row) > 1 and row[0].lower() == name.lower() and row[1].isdigit():
            pids.append(int(row[1]))
    return pids


# --- command line -----------------------------------------------------------------------------

USAGE = """python -m frametrace ext list              installed extensions
python -m frametrace ext install FOLDER    install one from a clone of its repo
python -m frametrace ext remove ID         uninstall (puts back files it left changed)
python -m frametrace ext run ID [ARGS...]  run one; ext run ID --help shows its options
python -m frametrace ext hash FOLDER       its content hash, as the Market's index lists it"""


def cli(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(USAGE)
        return 0
    command, rest = argv[0], argv[1:]
    try:
        if command == "list":
            found = discover()
            for inst in found:
                m = inst.manifest
                print(f"{m.id}  {m.name} {m.version}  {', '.join(m.games) or 'any game'}")
                print(f"    {m.purpose}")
                print(f"    Access: {m.access}")
            if not found:
                print(f"No extensions installed in {ROOT}")
            return 0
        if command == "install" and len(rest) == 1:
            m = install(Path(rest[0]))
            print(f"Installed {m.name} {m.version} ({m.id}).")
            print(f"Access: {m.access}")
            return 0
        if command == "remove" and len(rest) == 1:
            restored = remove(rest[0])
            for p in restored:
                print(f"Put back {p}")
            print(f"Removed {rest[0]}.")
            return 0
        if command == "run" and rest:
            return run(rest[0], rest[1:])
        if command == "hash" and len(rest) == 1:
            print(content_hash(Path(rest[0])))  # for the Market's index
            return 0
    except ExtensionError as e:
        print(e)
        return 1
    print(USAGE)
    return 2
