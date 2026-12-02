"""The System tweaks page and its test queue in the window (Tk; Windows is faked)."""

from __future__ import annotations

import json
import queue
from pathlib import Path

from test_analysis_report import fake_system
from test_gui_parts import _saved_captures

from frametrace import summary


def _window(tk_root, tmp_path, monkeypatch, states: dict, calls: list, queue=False, path=None):
    from frametrace import gui, hotkey, presentmon, sysinfo, tweaks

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

    saved: dict = {}  # what a switch replaced: Restore puts it back

    def fake_run(action, ids, every=False):
        calls.append((action, list(ids), every))
        for tid in list(saved) if every else ids:
            if action == "restore":
                states[tid] = saved.pop(tid, states[tid])
            else:
                saved.setdefault(tid, states[tid])
                states[tid] = action
        return {"ok": True, "error": "", "done": list(ids)}

    monkeypatch.setattr(gui, "SETTINGS_PATH", tmp_path / "settings.json")
    (tmp_path / "settings.json").write_text(json.dumps({"test_queue": queue}))
    monkeypatch.setattr(hotkey, "HotkeyListener", Listener)
    monkeypatch.setattr(sysinfo, "collect", fake_system)
    monkeypatch.setattr(presentmon, "find_presentmon", not_found)
    monkeypatch.setattr(tweaks, "probe", lambda: dict(states))
    monkeypatch.setattr(tweaks, "run", fake_run)
    root = tmp_path / "captures"
    first = _saved_captures(root, 1, apps=("cs2.exe",))[0]
    if path:  # the game's exe, as a capture records it: the per-game tweaks need it
        result = json.loads((first / "result.json").read_text())
        result["game"] = {**(result.get("game") or {}), "name": "Counter-Strike 2", "path": path}
        (first / "result.json").write_text(json.dumps(result))
    app = gui.App(tk_root, captures_root=root)
    monkeypatch.setattr(app, "kick_share", lambda: None)
    return app, root, first


def _settle(app) -> None:
    """Handle the window's events until its workers are quiet."""
    for _ in range(100):
        try:
            kind, p = app.events.get(timeout=3)
        except queue.Empty:
            return
        app.handle(kind, p)
        if app.events.empty() and not app.tweak_busy and not app.tweak_reading:
            return


def test_tweaks_page_switches_and_restores(tk_root, tmp_path, monkeypatch):
    from frametrace import tweaks
    from frametrace.instruments import Check, Switch

    states = {tw.id: "off" for tw in tweaks.CATALOG}
    states.update(hags="on", game_mode="on", sysmain="n/a", dynamic_tick="pending")
    calls: list = []
    app, _, _ = _window(tk_root, tmp_path, monkeypatch, states, calls)
    app.open_tweaks()
    _settle(app)
    tk_root.update()
    assert app.shown == "Tweaks" and app.tabs.winfo_manager() == ""
    assert app.shown_text.startswith("System tweaks on this PC")
    assert "- Core parking: default" in app.shown_text
    switches = [w for w in _walk(app.page_tweaks.inner) if isinstance(w, Switch)]
    assert len(switches) == len(tweaks.CATALOG)
    on = next(sw for sw in switches if sw.on)  # HAGS: neutral when on, never yellow
    assert on.itemcget(on.find_all()[0], "fill").lower() == app.t.c["text1"].lower()
    assert not next(sw for sw in switches if not sw.enabled).on  # SysMain isn't on this PC

    app.flip_tweak(tweaks.get("core_parking"))
    _settle(app)
    assert calls[-1] == ("on", ["core_parking"], False)
    assert app.tweak_states["core_parking"] == "on"
    app.flip_tweak(tweaks.get("hags"))  # on before Frametrace saw it: to Windows' default
    _settle(app)
    assert calls[-1] == ("off", ["hags"], False)
    app.restore_all_tweaks()
    _settle(app)
    assert calls[-1] == ("restore", [], True)

    # users don't get the test queue: no panel, no tick boxes
    assert not app.queue_on and "start" not in app.queue_widgets
    assert not any(isinstance(w, Check) for w in _walk(app.page_tweaks.inner))

    app.select(app.captures[0][0], add=False)  # a row in the rail leaves the page
    assert not app.view_tweaks and app.shown != "Tweaks"
    app.open_tweaks()
    _settle(app)
    app.on_close()


def test_the_queue_records_a_baseline_each_tweak_and_the_baseline_again(
    tk_root, tmp_path, monkeypatch
):
    from frametrace import gui, testqueue, tweaks

    states = {tw.id: "off" for tw in tweaks.CATALOG}
    states.update(hags="on", game_mode="on")
    calls: list = []
    app, root, first = _window(tk_root, tmp_path, monkeypatch, states, calls, queue=True)
    app.open_tweaks()
    _settle(app)
    app.benchmark_var.set("Mirage Benchmark")
    app.apply_benchmark()
    app.pick_all(False)
    app.pick_tweak("mpo", True)
    app.pick_tweak("hags", True)
    app.queue_runs_var.set(2)
    app.queue_mode_var.set(testqueue.BENCH)  # you record the runs
    app.start_queue()
    _settle(app)
    q = app.tweak_queue
    assert q is not None and [s.tweak for s in q.tested] == ["hags", "mpo"]
    assert q.todo(app.tweak_states) == (testqueue.RECORD, None)  # the baseline first

    n = 0

    def record(bench="Mirage Benchmark"):
        nonlocal n
        n += 1
        folder = root / f"20261201-10{n:02d}00-cs2"
        folder.mkdir()
        r = json.loads((first / "result.json").read_text())
        r["capture"]["started"] = f"2026-12-01T10:{n:02d}:00+01:00"
        r["user"] = {"benchmark": bench}
        r["system"]["tweaks"] = dict(states)
        (folder / "result.json").write_text(json.dumps(r))
        app.handle("done", {"folder": folder, "report": "report"})
        _settle(app)
        return folder

    b1, b2 = record(), record()
    assert ("off", ["hags"], False) in calls  # HAGS was on: tested by switching it off
    assert app.tweak_queue.step.tweak == "hags" and app.view_tweaks
    stray = record(bench="Dust Benchmark")
    assert "tagged Dust Benchmark" in app.queue_note
    assert summary.label(app.result_for(stray)) is None  # not counted, not touched
    h1, h2 = record(), record()
    assert calls[-2:] == [("restore", ["hags"], False), ("on", ["mpo"], False)]
    m1, m2 = record(), record()
    a1, a2 = record(), record()
    assert app.tweak_queue.todo(app.tweak_states)[0] == testqueue.DONE
    assert [summary.label(app.result_for(f)) for f in (b1, h1, m1, a1)] == [
        "Baseline",
        "HAGS on → off",
        "Multiplane overlay on → off",
        "Baseline again",
    ]
    for f in (b1, b2, h1, h2, m1, m2, a1, a2):
        user = app.result_for(f)["user"]
        assert user["baseline"] == b1.name and user["benchmark"] == "Mirage Benchmark"
    assert app.result_for(h2)["user"]["bundle"] == h1.name
    kept = testqueue.load_results()
    assert kept["hags"]["mode"] == "bench" and kept["hags"]["benchmark"] == "Mirage Benchmark"
    assert kept["hags"]["runs"] == 2 and kept["mpo"]["label"] == "Multiplane overlay on → off"
    assert kept["hags"]["layer"] == b1.name and kept["hags"]["line"]
    app.queue_results()
    assert app.profile_key == gui.LAYER_PAGE + b1.name and app.shown == "Baseline"
    assert app.tweak_queue is None and not testqueue.QUEUE_PATH.exists()
    app.on_close()


def test_a_queue_carries_on_after_a_restart(tk_root, tmp_path, monkeypatch):
    from frametrace import testqueue, tweaks

    states = {tw.id: "off" for tw in tweaks.CATALOG}
    q = testqueue.Queue.plan(["dynamic_tick"], states, 2, "Mirage Benchmark")
    q.steps[0].runs = ["20261201-100100-cs2", "20261201-100200-cs2"]
    q.at, q.steps[1].switched = 1, True
    q.save(testqueue.QUEUE_PATH)
    states["dynamic_tick"] = "pending"  # switched; Windows not restarted yet
    calls: list = []
    app, *_ = _window(tk_root, tmp_path, monkeypatch, states, calls)
    _settle(app)
    tk_root.update()
    assert app.view_tweaks and app.tweak_queue is not None
    assert app.tweak_queue.todo(app.tweak_states)[0] == testqueue.RESTART
    assert calls == []  # nothing to switch: Windows has to restart
    app.stop_queue()
    _settle(app)
    assert calls == [("restore", ["dynamic_tick"], False)]
    assert app.tweak_queue is None and not testqueue.QUEUE_PATH.exists()
    app.on_close()


def test_a_quick_queue_tests_every_tweak_without_a_game(tk_root, tmp_path, monkeypatch):
    from frametrace import systest, testqueue, tweaks

    states = {tw.id: "off" for tw in tweaks.CATALOG}
    calls: list = []
    app, root, _ = _window(tk_root, tmp_path, monkeypatch, states, calls, queue=True)
    monkeypatch.setattr(tweaks, "boot_time", lambda: 0.0)  # long ago: no settling wait

    runs: list[int] = []

    def fake_test(seconds=systest.SECONDS):
        runs.append(len(runs))
        wake = 40.0 if states["core_parking"] == "on" else 60.0  # core parking helps here
        return {"metrics": {"wake_p99": wake + runs[-1] % 2, "work_p50": 1.0, "pace_p99": 0.4}}

    monkeypatch.setattr(systest, "run_process", fake_test)
    shares: list = []
    monkeypatch.setattr(app, "kick_share", lambda: shares.append(1))
    app.open_tweaks()
    _settle(app)
    app.pick_all(False)
    app.pick_tweak("core_parking", True)
    app.pick_tweak("background_apps", True)
    shared_before = len(shares)
    app.queue_mode_var.set(testqueue.QUICK)
    app.queue_runs_var.set(2)
    app.start_queue()  # no benchmark tag needed in quick mode
    _settle(app)
    q = app.tweak_queue
    assert q is not None and q.quick
    assert q.todo(app.tweak_states)[0] == testqueue.DONE  # ran through on its own
    assert calls == [
        ("on", ["core_parking"], False), ("restore", ["core_parking"], False),
        ("on", ["background_apps"], False), ("restore", ["background_apps"], False),
    ]  # fmt: skip
    assert [len(s.tests) for s in q.steps] == [2, 2, 2, 2]
    text = q.results_text()
    assert "- Core parking default → off: Timer wake-up delay, 99th percentile" in text
    assert "- Background apps on → off: no clear change" in text
    saved = Path(q.saved_to)
    assert saved.parent == root.parent / "system-tests" and saved.exists()
    record = json.loads(saved.read_text(encoding="utf-8"))  # what sharing sends, before scrubbing
    assert record["system"]["cpu"] == app.system.cpu
    assert record["system"]["tweaks"]["core_parking"] == "off"  # put back after its test
    assert [(r["tweak"], r["target"], r["verdict"]) for r in record["results"]] == [
        ("core_parking", "on", "better"), ("background_apps", "on", "same"),
    ]  # fmt: skip
    assert len(shares) > shared_before  # with sharing on, the finished test goes out
    tk_root.update()
    assert app.shown_text == text and "Copy results" in _texts(app.page_tweaks.inner)
    app.handle("done", {"folder": root / "nothing", "report": "r"})  # captures don't count
    app.close_queue()
    assert app.tweak_queue is None
    kept = testqueue.load_results()  # the page remembers what was tested
    assert kept["core_parking"]["verdict"] == "better" and kept["core_parking"]["mode"] == "quick"
    assert kept["background_apps"]["verdict"] == "same"
    tk_root.update()
    texts = _texts(app.page_tweaks.inner)
    assert "1 of 8 on" not in texts and "· 1 tested" in texts  # Power and Background
    assert "Tested" in _rich(app.page_tweaks.inner) and "quick test" in _rich(app.page_tweaks.inner)
    assert "  Tested " in app.shown_text  # Copy tweaks carries the results
    app.on_close()


def test_presets_apply_and_restore_in_one_go(tk_root, tmp_path, monkeypatch):
    from frametrace import tweaks

    preset = tweaks.Preset(
        "steady", "Steadier frame times", "lows", ("core_parking", "game_capture", "hags"), "m"
    )
    monkeypatch.setattr(tweaks, "PRESETS", (preset,))
    desktop = tweaks.Machine(x3d_dual=False, hybrid=False, laptop=False, ram_gb=32, ssd=True,
                             build=26100)  # fmt: skip
    monkeypatch.setattr(tweaks, "detect", lambda: desktop)
    states = {tw.id: "off" for tw in tweaks.CATALOG}
    states["hags"] = "on"  # on before Frametrace: Apply leaves it, Restore leaves it
    calls: list = []
    app, *_ = _window(tk_root, tmp_path, monkeypatch, states, calls)
    app.open_tweaks()
    _settle(app)
    tk_root.update()
    assert "Steadier frame times" in _texts(app.page_tweaks.inner)
    app.apply_preset(preset)
    _settle(app)
    assert calls == [("on", ["core_parking", "game_capture"], False)]  # one UAC prompt
    assert tweaks.preset_state(preset, app.tweak_states) == "on"
    store = tweaks.Store.load()
    store.applied.update({"core_parking": {"saved": {}}, "game_capture": {"saved": {}}})
    store.save()
    app.restore_preset(preset)
    _settle(app)
    assert calls[-1] == ("restore", ["core_parking", "game_capture"], False)
    app.on_close()


def test_a_tweak_not_for_this_pc_has_no_switch_and_says_why(tk_root, tmp_path, monkeypatch):
    from frametrace import tweaks
    from frametrace.instruments import Switch

    laptop = tweaks.Machine(x3d_dual=False, hybrid=False, laptop=True, ram_gb=16, ssd=True,
                            build=26100)  # fmt: skip
    monkeypatch.setattr(tweaks, "detect", lambda: laptop)
    states = {tw.id: "off" for tw in tweaks.CATALOG}
    app, *_ = _window(tk_root, tmp_path, monkeypatch, states, [])
    app.open_tweaks()
    _settle(app)
    tk_root.update()
    page = app.page_tweaks.inner
    assert "not for this PC" in _texts(page) and "A laptop:" in _rich(page)
    gated = [tw for tw in tweaks.CATALOG if tweaks.gate(tw, laptop)]
    switches = [c for c in _walk(page) if isinstance(c, Switch)]
    assert gated and len(switches) == len(tweaks.CATALOG) - len(gated)
    assert not app._testable(tweaks.get("core_parking"), "off")
    app.on_close()


def _rich(w) -> str:
    """Every RichText's text under a widget."""
    from frametrace.instruments import RichText

    return " ".join(c.get("1.0", "end") for c in _walk(w) if isinstance(c, RichText))


def _texts(w) -> str:
    """Every label's text under a widget."""
    import tkinter as tk  # only where Tk is: the window tests skip without it

    return " ".join(str(c.cget("text")) for c in _walk(w) if isinstance(c, tk.Label))


def _walk(w):
    for child in w.winfo_children():
        yield child
        yield from _walk(child)


def test_per_game_tweaks_the_x3d_check_and_windows_settings(tk_root, tmp_path, monkeypatch):
    from frametrace import tweaks

    exe = r"C:\Games\cs2\game\bin\win64\cs2.exe"
    states = {tw.id: "off" for tw in (*tweaks.CATALOG, *tweaks.game_tweaks([exe]))}
    calls: list = []
    x3d = tweaks.Machine(x3d_dual=True, hybrid=False, laptop=False, ram_gb=64, ssd=True,
                         build=26100, gpus=2)  # fmt: skip
    monkeypatch.setattr(tweaks, "detect", lambda: x3d)
    found = [
        (True, "The power plan is Balanced, which the driver needs."),
        (False, "Game Mode is off. Switch it on under Graphics."),
    ]
    monkeypatch.setattr(tweaks, "probe_x3d", lambda: found)
    monkeypatch.setattr(
        tweaks, "probe_games",
        lambda paths: {tw.id: states.get(tw.id, "off") for tw in tweaks.game_tweaks(paths)},
    )  # fmt: skip
    app, *_ = _window(tk_root, tmp_path, monkeypatch, states, calls, path=exe)
    assert app.game_paths() == [("Counter-Strike 2", exe)]
    app.open_tweaks()
    _settle(app)
    tk_root.update()
    texts = _texts(app.page_tweaks.inner).replace("\u200a", "")  # silk titles are spaced
    rich = _rich(app.page_tweaks.inner)
    assert "X3D CHECK" in texts and "1 of 2 hold" in texts and "Game Mode is off" in rich
    assert "PER GAME" in texts and exe in rich  # the path wraps, so it is rich text
    assert "Fullscreen optimizations off" in texts and "GPU preference high performance" in texts
    assert "IN WINDOWS SETTINGS" in texts and "Do Not Disturb while you play" in rich
    # a per-game switch goes through the same path as any tweak
    fso = tweaks.find(f"game_fso@{exe}")
    app.flip_tweak(fso)
    _settle(app)
    assert calls[-1] == ("on", [f"game_fso@{exe}"], False)
    assert app.tweak_states[f"game_fso@{exe}"] == "on"
    text = app.tweaks_text(app.tweak_states, tweaks.Store.load())
    assert "Per game, Counter-Strike 2:" in text and "- Fullscreen optimizations: off" in text
    assert "X3D check:" in text and "- check: Game Mode is off" in text
    app.on_close()


def test_a_single_ccd_pc_on_windows_10_sees_no_x3d_check_or_settings_panel(
    tk_root, tmp_path, monkeypatch
):
    from frametrace import tweaks

    states = {tw.id: "off" for tw in tweaks.CATALOG}
    win10 = tweaks.Machine(x3d_dual=False, hybrid=False, laptop=False, ram_gb=32, ssd=True,
                           build=19045, gpus=1)  # fmt: skip
    monkeypatch.setattr(tweaks, "detect", lambda: win10)
    monkeypatch.setattr(tweaks, "probe_x3d", lambda: [(True, "never asked")])
    app, *_ = _window(tk_root, tmp_path, monkeypatch, states, [])
    app.open_tweaks()
    _settle(app)
    tk_root.update()
    texts = _texts(app.page_tweaks.inner).replace("\u200a", "")
    assert "X3D CHECK" not in texts and "IN WINDOWS SETTINGS" not in texts
    assert "PER GAME" not in texts  # no capture with an exe path
    assert app.x3d_status is None
    app.on_close()
