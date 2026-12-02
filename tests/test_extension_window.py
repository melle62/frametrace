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
        "--runs",
    ):
        folder = write_ext(tmp_path / "b", CODE, options=bad)
        with pytest.raises(extension.ExtensionError):
            extension.Manifest.read(folder)


def _window(tk_root, tmp_path, monkeypatch):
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
    write_ext(ext_root / "demo-ext", CODE, games=["CS2.exe"], options=OPTIONS)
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
