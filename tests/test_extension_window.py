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


AA = [{"label": w, "value": v} for w, v in (("None", "0"), ("2X", "2"), ("4X", "4"), ("8X", "8"))]
MULTI = {"arg": "--aa", "label": "AA", "kind": "multi", "choices": [{"label": "2X", "value": "2"}]}
PLANNER = [
    {"arg": "--order", "label": "Order", "kind": "choice", "group": "Capture planner",
     "default": "rounds",
     "choices": [{"label": "Rounds", "value": "rounds"}, {"label": "Blocks", "value": "blocks"}]},
    {"arg": "--every", "label": "Baseline every", "kind": "int", "group": "Capture planner",
     "default": 3, "min": 1, "max": 10},
    {"arg": "--warmup", "label": "Warm-up run", "kind": "flag", "group": "Capture planner"},
    {"arg": "--aa-base", "label": "Anti-aliasing baseline", "kind": "choice",
     "group": "Settings", "row": "Anti-aliasing", "column": "Baseline",
     "choices": [{"label": "Yours", "value": None}, *AA]},
    {"arg": "--aa", "label": "Anti-aliasing tests", "kind": "multi", "group": "Settings",
     "row": "Anti-aliasing", "column": "Test", "choices": AA},
    {"arg": "--fsr-base", "label": "FSR baseline", "kind": "choice", "group": "Settings",
     "row": "FSR", "column": "Baseline",
     "choices": [{"label": "Yours", "value": None}, {"label": "Off", "value": "0"}]},
    {"arg": "--fsr", "label": "FSR tests", "kind": "multi", "group": "Settings", "row": "FSR",
     "column": "Test", "choices": [{"label": "Off", "value": "0"}, {"label": "On", "value": "1"}]},
]  # fmt: skip


def test_argv_for_a_planner():
    """Several values of one option (multi) are joined with commas in the choices' order;
    nothing picked, or a value saved before the option was a multi (a flag's True), leaves it
    out."""
    argv = extension.argv_for(PLANNER, {"--aa": ["8", "2"], "--aa-base": "4", "--fsr": True})
    assert argv == ["--order", "rounds", "--every", "3", "--aa-base", "4", "--aa", "2,8"]
    assert "--aa" not in extension.argv_for(PLANNER, {"--aa": []})


def test_argv_for_follows_the_manifest():
    argv = extension.argv_for(OPTIONS, {"--runs": "99", "--label": "  MSAA 4x "})
    assert argv == ["--runs", "30", "--label", "MSAA 4x"]  # kept within max; null choice left out
    argv = extension.argv_for(OPTIONS, {"--runs": "x", "--runs-per-launch": "1", "--wait": True})
    assert argv == ["--runs", "5", "--runs-per-launch", "1", "--wait"]


def test_manifest_options_are_checked(tmp_path):
    ok = write_ext(tmp_path / "a", CODE, options=OPTIONS + PLANNER)
    assert [o["arg"] for o in extension.Manifest.read(ok).options][:2] == ["--runs",
                                                                             "--runs-per-launch"]  # fmt: skip
    for bad in (
        [{"arg": "runs", "label": "Runs", "kind": "int"}],
        [{"arg": "--runs", "label": "Runs", "kind": "slider"}],
        [{"arg": "--x", "label": "X", "kind": "choice", "choices": []}],
        [{"arg": "--runs", "label": "", "kind": "int"}],
        [{"arg": "--runs", "label": "Runs", "kind": "int", "max": "10"}],
        [{"arg": "--aa", "label": "Anti-aliasing", "kind": "flag", "group": ""}],
        [{"arg": "--aa", "label": "AA", "kind": "flag", "group": "S", "row": "AA"}],  # no column
        [{"arg": "--aa", "label": "AA", "kind": "flag", "row": "AA", "column": "Test"}],  # group
        [{**MULTI, "choices": [{"label": "2X", "value": None}]}],  # a multi's values are words
        [{**MULTI, "choices": [{"label": "2X", "value": "2,4"}]}],  # without commas
        [{**MULTI, "default": "2"}],  # its default is a list
        "--runs",
    ):  # fmt: skip
        folder = write_ext(tmp_path / "b", CODE, options=bad)
        with pytest.raises(extension.ExtensionError):
            extension.Manifest.read(folder)


def _window(tk_root, tmp_path, monkeypatch, options=OPTIONS, code=CODE):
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
    write_ext(ext_root / "demo-ext", code, games=["CS2.exe"], options=options)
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


PREVIEW_CODE = """
def preview(look, argv):
    if "--boom" in argv:
        raise ValueError("boom")
    return ["plan " + " ".join(argv), "about 12 min"]
"""
PREVIEW = CODE + PREVIEW_CODE


def _start(page):
    from frametrace.instruments import FlatButton

    return next(w for w in _walk(page)
                if isinstance(w, FlatButton) and w.text.cget("text") == "Start")  # fmt: skip


def test_a_planner_draws_its_groups_a_table_and_its_preview(tk_root, tmp_path, monkeypatch):
    """Auto CS2 Benchmark's Capture planner (Melvin, 2026-12-03): fields in a group, the
    settings as a table (a baseline and test values per setting), and the plan the extension
    previews, redrawn as the fields change, with Start under it."""
    from tkinter import ttk

    from frametrace import gui
    from frametrace.instruments import Check, Segmented

    options = [{"arg": "--label", "label": "Name", "kind": "text"}, *PLANNER,
               {"arg": "--boom", "label": "Break the preview", "kind": "flag"}]  # fmt: skip
    app, h = _window(tk_root, tmp_path, monkeypatch, options=options, code=PREVIEW)
    tk_root.deiconify()
    tk_root.geometry("1200x900")
    app.open_profile(h.key)
    for _ in range(4):
        tk_root.update()
    page = app.page_profile
    texts = _texts(page)
    for word in ("capture planner", "settings", "anti-aliasing", "fsr", "baseline", "test"):
        assert word in texts
    assert "plan --order rounds --every 3" in texts and "about 12 min" in texts
    assert any(isinstance(w, Segmented) for w in _walk(page))  # Order: two choices
    assert any(isinstance(w, Check) for w in _walk(page))  # Warm-up run
    boxes = [w for w in _walk(page) if isinstance(w, ttk.Combobox)]
    multis = [b for b in boxes if hasattr(b, "menu")]
    lists = [b for b in boxes if not hasattr(b, "menu") and str(b.cget("state")) == "readonly"]
    assert len(multis) == 2 and len(lists) == 2  # the table: a list and a multi per row
    aa_base, aa = lists[0], multis[0]
    assert int(aa_base.grid_info()["row"]) == int(aa.grid_info()["row"])  # one row each
    assert int(aa_base.grid_info()["column"]) < int(aa.grid_info()["column"])
    start = _start(page)
    assert start.winfo_rooty() > aa.winfo_rooty()  # under the plan, the last thing to read
    assert _right(start) <= _right(start.master)
    aa.menu.invoke(1)  # tick 2X
    aa.menu.invoke(3)  # and 8X: the menu wasn't opened by a click, so it isn't posted again
    tk_root.update()  # (on Windows a posted menu would wait for a click: CI hung, 2026-12-03)
    assert app.ext_values("demo-ext")["--aa"] == ["2", "8"]
    assert aa.get() == "2X, 8X"
    aa_base.set("4X")
    aa_base.event_generate("<<ComboboxSelected>>")
    assert app.ext_values("demo-ext")["--aa-base"] == "4"
    aa_base.event_generate("<Button-5>", x=2, y=2)  # the wheel scrolls the page, not the value
    assert aa_base.get() == "4X"
    assert _pump(tk_root, lambda: "plan --order rounds --every 3 --aa-base 4 --aa 2,8"
                 in _texts(app.page_profile))  # fmt: skip
    boom = next(w for w in _walk(page)
                if isinstance(w, Check) and "break the preview" in _texts(w))  # fmt: skip
    boom.toggle()
    assert _pump(tk_root, lambda: "preview failed: boom" in _texts(app.page_profile))
    assert gui.EXT_PREVIEW_MS <= 500  # redrawn soon after a change, not on every keystroke
    app.on_close()


def test_an_extension_without_a_preview_keeps_start_in_its_row(tk_root, tmp_path, monkeypatch):
    app, h = _window(tk_root, tmp_path, monkeypatch, options=OPTIONS + PLANNER)
    tk_root.deiconify()
    tk_root.geometry("1200x900")
    app.open_profile(h.key)
    for _ in range(4):
        tk_root.update()
    start = _start(app.page_profile)
    texts = _texts(start.master)
    assert "runs" in texts and "name" in texts  # the row of fields without a group
    assert app.ext_preview is None
    app.on_close()


LIBRARY = {
    "arg": "--map", "label": "Map", "kind": "choice", "default": "ours",
    "choices": [{"label": "Our map", "value": "ours"}],
    "add": {"label": "Add map", "title": "Add a map", "prompt": "Its ID and name."},
}  # fmt: skip
LIBRARY_CODE = (
    CODE
    + """
def add_choice(look, arg, text):
    parts = text.split()
    if len(parts) != 2 or not parts[0].isdigit():
        return "Type the map's ID, then its name."
    return {"label": parts[1] + " (" + parts[0] + ")", "value": parts[0] + ":" + parts[1]}
"""
)


def test_a_choice_the_user_adds_to_is_checked(tmp_path):
    ok = write_ext(tmp_path / "a", CODE, options=[LIBRARY])
    assert extension.Manifest.read(ok).options[0]["add"]["label"] == "Add map"
    for bad in (
        [{**LIBRARY, "kind": "multi", "default": ["ours"]}],  # only a choice takes add
        [{**LIBRARY, "add": "Add map"}],
        [{**LIBRARY, "add": {"label": 3}}],
    ):
        folder = write_ext(tmp_path / "b", CODE, options=bad)
        with pytest.raises(extension.ExtensionError):
            extension.Manifest.read(folder)


def test_argv_for_keeps_an_added_choice_and_drops_a_removed_one():
    added = {"--map": [{"label": "de_dust2 (1)", "value": "1:de_dust2"}]}
    assert extension.argv_for([LIBRARY], {"--map": "1:de_dust2"}, added) == ["--map", "1:de_dust2"]
    assert extension.argv_for([LIBRARY], {"--map": "2:gone"}, added) == ["--map", "ours"]
    assert extension.argv_for([LIBRARY], {"--map": "2:gone"}) == ["--map", "2:gone"]  # as before


def test_with_choice_adds_once_and_refuses_a_label_twice():
    dust = {"label": "de_dust2 (1)", "value": "1:de_dust2"}
    assert extension.with_choice(LIBRARY, [], dust) == [dust]
    assert extension.with_choice(LIBRARY, [dust], dict(dust)) == [dust]  # not twice
    own = {"label": "Our map", "value": "ours"}
    assert extension.with_choice(LIBRARY, [dust], own) == [dust]  # the manifest's own
    with pytest.raises(extension.ExtensionError, match="in the list already"):
        extension.with_choice(LIBRARY, [dust], {"label": "de_dust2 (1)", "value": "2:x"})
    with pytest.raises(extension.ExtensionError, match="in the list already"):
        extension.with_choice(LIBRARY, [], {"label": "Our map", "value": "9:other"})


def test_add_choice_asks_the_extension(tmp_path):
    folder = write_ext(tmp_path / "with", LIBRARY_CODE, options=[LIBRARY])
    inst = extension.Installed(folder, extension.Manifest.read(folder))
    got = extension.add_choice(inst, "--map", "  3240880604   de_dust2 ")
    assert got == {"label": "de_dust2 (3240880604)", "value": "3240880604:de_dust2"}
    with pytest.raises(extension.ExtensionError, match="Type the map's ID"):
        extension.add_choice(inst, "--map", "dust")
    with pytest.raises(extension.ExtensionError, match="Type something"):
        extension.add_choice(inst, "--map", "   ")
    plain = write_ext(tmp_path / "without", CODE, options=[LIBRARY])
    inst = extension.Installed(plain, extension.Manifest.read(plain))
    assert extension.add_choice(inst, "--map", "x y") == {"label": "x y", "value": "x y"}
    broken = write_ext(tmp_path / "broken", CODE + "\ndef add_choice(look, arg, text):\n"
                       "    return {'label': '', 'value': 'v'}\n", options=[LIBRARY])  # fmt: skip
    inst = extension.Installed(broken, extension.Manifest.read(broken))
    with pytest.raises(extension.ExtensionError, match="gave no choice"):
        extension.add_choice(inst, "--map", "x")


def test_the_user_adds_a_map_picks_it_and_removes_it(tk_root, tmp_path, monkeypatch):
    """Auto CS2 Benchmark's map library (Melvin, 2026-12-04): any Workshop map by its ID and
    name, kept between runs, picked from the list, removed again."""
    from tkinter import ttk

    from frametrace import gui
    from frametrace.instruments import FlatButton

    options = [LIBRARY, {"arg": "--label", "label": "Name", "kind": "text"}]
    app, h = _window(tk_root, tmp_path, monkeypatch, options=options, code=LIBRARY_CODE)
    asked = []
    answers = iter(["dust", "3240880604 de_dust2"])

    def ask(app_, title, prompt, initial="", choices=None, action="Save"):
        asked.append((title, prompt, initial, action))
        return next(answers)

    monkeypatch.setattr(gui.TextDialog, "ask", staticmethod(ask))
    app.open_profile(h.key)
    tk_root.update()
    texts = _texts(app.page_profile)
    assert "add map" in texts and "remove" not in texts
    inst = app.extensions_for(h)[0]
    add = next(w for w in _walk(app.page_profile)
               if isinstance(w, FlatButton) and w.text.cget("text") == "Add map")  # fmt: skip
    add.command()
    tk_root.update()
    assert [a[0] for a in asked] == ["Add a map", "Add a map"] and asked[0][3] == "Add"
    assert asked[1][1].startswith("Type the map's ID") and asked[1][2] == "dust"  # asked again
    saved = json.loads((tmp_path / "settings.json").read_text())
    assert saved["ext_choices"]["demo-ext"]["--map"] == [
        {"label": "de_dust2 (3240880604)", "value": "3240880604:de_dust2"}
    ]
    assert saved["ext_options"]["demo-ext"]["--map"] == "3240880604:de_dust2"
    assert app.ext_argv(inst) == ["--map", "3240880604:de_dust2"]
    box = next(w for w in _walk(app.page_profile) if isinstance(w, ttk.Combobox))
    assert box.get() == "de_dust2 (3240880604)"
    assert list(box.cget("values")) == ["Our map", "de_dust2 (3240880604)"]
    assert "remove" in _texts(app.page_profile)
    box.set("Our map")  # picking the built-in one hides Remove
    box.event_generate("<<ComboboxSelected>>")
    tk_root.update()
    assert app.ext_argv(inst) == ["--map", "ours"] and "remove" not in _texts(app.page_profile)
    app.set_ext_value("demo-ext", "--map", "3240880604:de_dust2")
    app.render_main()
    tk_root.update()
    remove = next(w for w in _walk(app.page_profile)
                  if isinstance(w, FlatButton) and w.text.cget("text") == "Remove")  # fmt: skip
    remove.command()
    tk_root.update()
    assert app.ext_added("demo-ext") == {"--map": []}
    assert app.ext_argv(inst) == ["--map", "ours"]
    assert "remove" not in _texts(app.page_profile)
    app.on_close()
