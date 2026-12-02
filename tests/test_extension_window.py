"""An installed extension on its game's page in the window: options, Start, lines, Stop."""

from __future__ import annotations

import contextlib
import json
import time

import pytest
from test_extension import write_ext
from test_gui_parts import _saved_captures, fake_system

from frametrace import extension

CODE = """
def run(host, argv):
    host.say("args " + " ".join(argv))
    if "--wait" in argv:
        while True:
            host.sleep(0.05)  # Stop in the window raises Stopped here
    host.say("Run 1: recorded.")
    return 0
"""
OPTIONS = [
    {"arg": "--runs", "label": "Runs", "kind": "int", "default": 5, "min": 1, "max": 30},
    {"arg": "--runs-per-launch", "label": "Launches", "kind": "choice", "default": None,
     "choices": [{"label": "One for all", "value": None}, {"label": "One per run", "value": "1"}]},
    {"arg": "--label", "label": "Name", "kind": "text"},
    {"arg": "--wait", "label": "Wait", "kind": "flag"},
]  # fmt: skip


def test_argv_for_follows_the_manifest():
    argv = extension.argv_for(OPTIONS, {"--runs": "99", "--label": "  MSAA 4x "})
    assert argv == ["--runs", "30", "--label", "MSAA 4x"]  # kept within max; null choice left out
    argv = extension.argv_for(OPTIONS, {"--runs": "x", "--runs-per-launch": "1", "--wait": True})
    assert argv == ["--runs", "5", "--runs-per-launch", "1", "--wait"]


def test_manifest_options_are_checked(tmp_path):
    ok = write_ext(tmp_path / "a", CODE, options=OPTIONS)
    assert [o["arg"] for o in extension.Manifest.read(ok).options][:2] == ["--runs",
                                                                             "--runs-per-launch"]  # fmt: skip
    for bad in (
        [{"arg": "runs", "label": "Runs", "kind": "int"}],
        [{"arg": "--runs", "label": "Runs", "kind": "slider"}],
        [{"arg": "--x", "label": "X", "kind": "choice", "choices": []}],
        [{"arg": "--runs", "label": "", "kind": "int"}],
        [{"arg": "--runs", "label": "Runs", "kind": "int", "max": "10"}],
        [{"arg": "--runs", "label": "Runs", "kind": "int", "group": "Test"}],  # flags only
        [{"arg": "--aa", "label": "Anti-aliasing", "kind": "flag", "group": ""}],
        "--runs",
    ):
        folder = write_ext(tmp_path / "b", CODE, options=bad)
        with pytest.raises(extension.ExtensionError):
            extension.Manifest.read(folder)


def _window(tk_root, tmp_path, monkeypatch, options=OPTIONS):
    from frametrace import gui, hotkey, presentmon, sysinfo

    class Listener:
        def __init__(self, key, cb):
            self.hotkey = key

        def start_and_wait(self):
            return None

        def is_alive(self):
            return True

        def stop(self):
            pass

    def not_found():
        raise presentmon.PresentMonNotFound("not here")

    monkeypatch.setattr(gui, "SETTINGS_PATH", tmp_path / "settings.json")
    monkeypatch.setattr(hotkey, "HotkeyListener", Listener)
    monkeypatch.setattr(sysinfo, "collect", fake_system)
    monkeypatch.setattr(presentmon, "find_presentmon", not_found)
    monkeypatch.setattr(extension, "DATA_ROOT", tmp_path / "extension-data")
    monkeypatch.setattr(extension, "APP_DIR", tmp_path)
    ext_root = tmp_path / "extensions"
    write_ext(ext_root / "demo-ext", CODE, games=["CS2.exe"], options=options)
    write_ext(ext_root / "other-ext", CODE, id="other-ext", games=["DayZ_x64.exe"])
    root = tmp_path / "captures"
    folders = _saved_captures(root, apps=("cs2.exe", "cs2.exe", "DayZ_x64.exe"))
    app = gui.App(tk_root, captures_root=root, extensions_root=ext_root)
    tk_root.update()
    h = next(h for h in app.feed if not h.custom and any(folders[0] in s.folders for s in h.setups))
    return app, h


def _pump(tk_root, until, seconds=5.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not until():
        tk_root.update()
        time.sleep(0.02)
    return until()


def _texts(widget) -> list[str]:
    """Every text under a widget, silk labels read back as words ("D E M O" is "Demo")."""
    out = []
    for w in widget.winfo_children():
        with contextlib.suppress(Exception):  # widgets without a text
            out.append(str(w.cget("text")).replace("\u200a", "").casefold())
        out += _texts(w)
    return out


def test_a_game_s_page_runs_its_extension_with_the_options_set(tk_root, tmp_path, monkeypatch):
    app, h = _window(tk_root, tmp_path, monkeypatch)
    assert [i.manifest.id for i in app.extensions_for(h)] == ["demo-ext"]  # not DayZ's
    app.open_profile(h.key)
    tk_root.update()
    texts = _texts(app.page_profile)
    assert {"demo", "runs", "launches", "start", "one per run"} <= set(texts)
    app.set_ext_value("demo-ext", "--runs", "3")
    app.set_ext_value("demo-ext", "--runs-per-launch", "1")
    inst = app.extensions_for(h)[0]
    app.start_extension(inst)
    assert _pump(tk_root, lambda: app.ext_run["state"] == "done")
    assert app.ext_run["lines"] == ["args --runs 3 --runs-per-launch 1", "Run 1: recorded."]
    saved = json.loads((tmp_path / "settings.json").read_text())["ext_options"]
    assert saved["demo-ext"] == {"--runs": "3", "--runs-per-launch": "1"}
    texts = _texts(app.page_profile)
    assert "run 1: recorded." in texts and "close" in texts
    app.dismiss_extension()
    assert app.ext_run is None
    app.on_close()


def test_stop_and_closing_the_window_mid_run(tk_root, tmp_path, monkeypatch):
    app, h = _window(tk_root, tmp_path, monkeypatch)
    app.open_profile(h.key)
    app.set_ext_value("demo-ext", "--wait", True)
    inst = app.extensions_for(h)[0]
    app.start_extension(inst)
    assert _pump(tk_root, lambda: app.ext_run["lines"])
    assert app.ext_running()
    app.toggle_capture()  # the window's own capture waits: nothing happens
    app.on_close()  # asks first
    assert app.confirm and app.confirm[0].startswith("An auto benchmark is running")
    assert not app.closed
    app._stop_then_close()
    assert _pump(tk_root, lambda: app.closed)
    assert app.ext_run["state"] == "stopped" and app.ext_run["lines"][-1] == "Stopped."


FLAGS = [
    {"arg": f"--setting-number-{i}", "label": f"Setting number {i}", "kind": "flag",
     "group": "Settings to test"}
    for i in range(11)
]  # fmt: skip


def _walk(widget):
    for w in widget.winfo_children():
        yield w
        yield from _walk(w)


def _right(w) -> int:
    return w.winfo_rootx() + w.winfo_width()


def _gaps(checks) -> list[int]:
    """The space between each checkbox and the one right of it in the same grid row."""
    at = {(int(c.grid_info()["row"]), int(c.grid_info()["column"])): c for c in checks}
    return [nb.winfo_rootx() - _right(c) for (r, k), c in at.items() if (nb := at.get((r, k + 1)))]


def test_many_flags_sit_in_a_grid_under_the_row(tk_root, tmp_path, monkeypatch):
    """A settings queue's checkboxes (Auto CS2 Benchmark, 2026-12-02): one row of 11 pushed
    Start off the panel, so flags wrap in a grid under their group's heading."""
    from frametrace.instruments import Check, FlatButton

    app, h = _window(tk_root, tmp_path, monkeypatch, options=OPTIONS + FLAGS)
    tk_root.deiconify()
    tk_root.geometry("1400x900")
    app.open_profile(h.key)
    for _ in range(4):
        tk_root.update()
    texts = _texts(app.page_profile)
    assert "settings to test" in texts
    assert all(f"setting number {i}" in texts for i in range(11)) and "wait" in texts
    checks = [w for w in _walk(app.page_profile) if isinstance(w, Check)]
    assert len(checks) == 12  # --wait, ungrouped, in a grid of its own
    grouped = checks[1:]
    start = next(w for w in _walk(app.page_profile)
                 if isinstance(w, FlatButton) and w.text.cget("text") == "Start")  # fmt: skip
    panel = start.master.master  # the row's panel
    assert start.winfo_ismapped() and start.winfo_width() > 1
    assert _right(start) <= _right(panel)
    assert all(c.winfo_ismapped() and _right(c) <= _right(panel) for c in grouped)
    rows = {int(c.grid_info()["row"]) for c in grouped}
    wide = 1 + max(int(c.grid_info()["column"]) for c in grouped)
    assert len(rows) > 1 and wide > 1
    assert all(c.winfo_rooty() > start.winfo_rooty() for c in grouped)  # under the row
    assert min(_gaps(grouped)) >= 8
    tk_root.geometry("1000x900")  # narrower: fewer columns, still inside
    for _ in range(4):
        tk_root.update()
    assert 1 + max(int(c.grid_info()["column"]) for c in grouped) <= wide
    assert all(_right(c) <= _right(panel) for c in grouped)
    assert min(_gaps(grouped)) >= 8  # Dev check, 2026-12-02: at 1000 px the columns touched
    grouped[0].toggle()
    grouped[3].toggle()
    argv = extension.argv_for(app.extensions_for(h)[0].manifest.options, app.ext_values("demo-ext"))
    assert argv[-2:] == ["--setting-number-0", "--setting-number-3"]
    app.on_close()


def test_a_long_run_line_keeps_stop_on_the_panel(tk_root, tmp_path, monkeypatch):
    from frametrace.instruments import FlatButton

    app, h = _window(tk_root, tmp_path, monkeypatch, options=OPTIONS + FLAGS)
    tk_root.deiconify()
    tk_root.geometry("1000x900")
    app.open_profile(h.key)
    for o in FLAGS + [{"arg": "--wait"}]:
        app.set_ext_value("demo-ext", o["arg"], True)
    app.start_extension(app.extensions_for(h)[0])
    assert _pump(tk_root, lambda: app.ext_run["lines"])
    for _ in range(4):
        tk_root.update()
    stop = next(w for w in _walk(app.page_profile)
                if isinstance(w, FlatButton) and w.text.cget("text") == "Stop")  # fmt: skip
    assert len(" ".join(app.ext_run["argv"])) > 200  # wider than the panel
    assert stop.winfo_ismapped() and stop.winfo_width() > 1
    assert _right(stop) <= _right(stop.master)
    app.stop_extension()
    assert _pump(tk_root, lambda: app.ext_run["state"] == "stopped")
    app.on_close()
