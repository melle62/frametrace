"""Trace buckets, summary wording, theme helpers and a smoke test of the window."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path

import pytest
from test_analysis_report import fake_system, make_rows, result_for

from frametrace import goals, report, summary, theme, trace


def test_trace_buckets_and_hitches():
    rows = make_rows(n=6000, ft=2.0, spikes_every=1500)
    tr = trace.build(rows, buckets=100)
    assert tr is not None and tr.buckets == 100
    for lo, mid, hi in zip(tr.p5, tr.p50, tr.p95, strict=True):
        assert lo <= mid <= hi
    assert all(g is not None for g in tr.gpu) and all(c is not None for c in tr.cpu)
    assert len(tr.hitches) == 3  # every 1500th frame is 6x long; the first one is skipped
    assert all(ms == pytest.approx(12.0) for _, ms in tr.hitches)
    assert tr.duration_s == pytest.approx(10.95, abs=0.2)  # 12 s of frames minus the first second
    assert tr.peak_ms() >= 2.0
    # frames per second in each bucket: 2 ms frames run at 500, a bucket with a hitch dips
    assert all(v is not None for v in tr.fps)
    assert sorted(tr.fps)[len(tr.fps) // 2] == pytest.approx(500, rel=0.03)
    for t_s, _ms in tr.hitches:
        i = min(tr.buckets - 1, int(t_s / tr.duration_s * tr.buckets))
        assert tr.fps[i] < tr.peak_fps()
    assert tr.fps_line() is tr.fps


def test_trace_format_1_still_opens(tmp_path):
    """A trace.json from before the FPS screen: no fps saved. With no CSV beside it, it opens
    as it is and its FPS line comes from the median frame time."""
    tr = trace.build(make_rows(n=2000), buckets=50)
    old = {k: v for k, v in asdict(tr).items() if k != "fps"} | {"format": 1}
    (tmp_path / trace.TRACE_FILE).write_text(json.dumps(old))
    back = trace.get(tmp_path, {"capture": {"pid": 7}})
    assert back is not None and back.format == 1 and back.fps == []
    assert back.fps_line() == [pytest.approx(1000 / v, rel=1e-3) for v in back.p50]
    assert back.peak_fps() > 0


def test_trace_save_load_roundtrip(tmp_path):
    tr = trace.build(make_rows(n=2000), buckets=50)
    trace.save(tr, tmp_path)
    back = trace.load(tmp_path)
    assert back == tr
    (tmp_path / trace.TRACE_FILE).write_text("{not json")
    assert trace.load(tmp_path) is None


def test_trace_rebuilt_from_csv_for_old_captures(tmp_path):
    rows = make_rows(n=3000)
    header_file = Path(__file__).parent / "fixtures/headers/presentmon-2.6.0-default.csv"
    header = header_file.read_text().splitlines()[0].strip().split(",")
    with open(tmp_path / "presentmon.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            rec = dict.fromkeys(header, "NA")
            rec.update(
                Application="game.exe", ProcessID="7", SwapChainAddress="0x1", PresentRuntime="DXGI",
                SyncInterval="0", AllowsTearing="1", PresentMode=r["present_mode"],
                TimeInMs=f"{r['time_s'] * 1000:.4f}", MsBetweenPresents=f"{r['ms_between_presents']:.4f}",
                MsBetweenAppStart=f"{r['ms_frame_time']:.4f}", MsCPUBusy=f"{r['ms_cpu_busy']:.4f}",
                MsCPUWait=f"{r['ms_cpu_wait']:.4f}", MsGPUBusy=f"{r['ms_gpu_busy']:.4f}",
            )  # fmt: skip
            w.writerow([rec[h] for h in header])
    result = result_for(rows)
    result["capture"]["pid"] = 7
    tr = trace.get(tmp_path, result)
    assert tr is not None and tr.buckets == trace.BUCKETS
    assert (tmp_path / trace.TRACE_FILE).is_file()  # cached for next time
    assert trace.get(tmp_path / "missing", result) is None
    # a format-1 trace.json with its CSV beside it is rebuilt once, with its frame rate
    old = {k: v for k, v in asdict(tr).items() if k != "fps"} | {"format": 1}
    (tmp_path / trace.TRACE_FILE).write_text(json.dumps(old))
    again = trace.get(tmp_path, result)
    assert again is not None and again.format == trace.TRACE_FORMAT and again.fps == tr.fps
    assert trace.load(tmp_path).format == trace.TRACE_FORMAT  # saved for next time


@pytest.mark.parametrize(
    ("gpu_frac", "cpu_wait", "head"),
    [((0.95, 0.99), 0.05, "GPU-limited."), ((0.3, 0.5), 0.05, "CPU-limited.")],
)
def test_verdict_headlines(gpu_frac, cpu_wait, head):
    r = result_for(make_rows(gpu_frac=gpu_frac, cpu_wait_frac=cpu_wait))
    h, sentence = summary.verdict(r)
    assert h == head
    assert sentence.endswith(".") and "%" in sentence


def test_verdict_for_cap_and_missing_gpu_data():
    capped = result_for(make_rows(n=4000, ft=5.0, jitter=0.0, gpu_frac=(0.3, 0.4)))
    assert summary.verdict(capped)[0] == "Capped at 200 FPS."
    rows = make_rows()
    for r in rows:
        r["ms_gpu_busy"] = None
    assert summary.verdict(result_for(rows))[0] == "No bottleneck data."


def test_readouts_split_legend_and_rail_row():
    r = result_for(make_rows(n=8000, gpu_frac=(0.95, 0.99)))
    ro = summary.readouts(r)
    assert [x.title for x in ro] == [
        "Average",
        "1% low",
        "CPU-side 1% low",
        "PC latency",
        "0.1% low",
    ]
    assert ro[0].unit == "FPS" and float(ro[0].value.replace(",", "")) == pytest.approx(
        500, rel=0.05
    )
    assert ro[3].value is None and ro[3].sub == "needs NVIDIA Reflex"
    r["analysis"]["display"]["pc_latency_ms"], r["analysis"]["display"]["pc_latency_p95_ms"] = (
        6.83,
        10.49,
    )
    ro = summary.readouts(r)
    assert ro[3].value == "6.8" and ro[4].title == "P95 latency" and ro[4].value == "10.5"
    assert "REFLEX" in summary.tags(r)
    legend = summary.split_legend(r)  # the Details panel's numbers, next to what they explain
    assert [(k, n) for k, n, _, _ in legend] == [
        ("ch2", "GPU"),
        ("ch3", "CPU"),
        ("text4", "Waiting"),
    ]
    assert legend[0][3].startswith("busy ") and legend[0][3].endswith(" ms")
    assert legend[2][3] is None or legend[2][3].startswith("in Present ")
    notes = summary.trace_notes(r)
    assert [n[0] for n in notes] == ["Hitches", "Not displayed"] and notes[0][1].isdigit()
    groups = summary.readout_groups(ro)
    assert [g for g, _ in groups] == ["Frame rate", "Latency"]
    assert all(v.unit == "FPS" for v in groups[0][1]) and ro[3] in groups[1][1]
    level, name, meta, fps, sub = summary.rail_row(r)
    assert name == "game.exe" and level == "ok" and "s" in meta and float(fps) > 0
    assert sub.startswith(("GPU", "CPU"))
    short = result_for(make_rows(n=3000))  # 6 s, minus the skipped first second
    assert summary.rail_row(short)[0] == "warn" and summary.rail_row(short)[4] == "short"


def test_compare_deltas_noise_and_direction():
    a = result_for(make_rows(n=8000, gpu_frac=(0.95, 0.99)))
    slower = result_for(make_rows(n=8000, ft=2.2, gpu_frac=(0.95, 0.99), seed=3))
    groups = dict(summary.compare_deltas(a, slower))
    assert list(groups) == ["Frame rate", "Frame times", "Load per frame"]  # no latency data
    avg = groups["Frame rate"][0]
    assert (
        avg.label == "Average"
        and avg.status == "worse"
        and avg.change == pytest.approx(-9.1, abs=1)
    )
    assert avg.change_text().startswith("-") and avg.change_text().endswith("%")
    assert groups["Frame times"][0].status == "worse"  # longer median frame time
    assert groups["Load per frame"][0].status == "changed"  # GPU busy has no better direction
    same = result_for(make_rows(n=8000, gpu_frac=(0.95, 0.99), seed=2))
    assert dict(summary.compare_deltas(a, same))["Frame rate"][0].status == "same"


def test_compare_verdict_and_system_changes():
    a = result_for(make_rows(n=8000, gpu_frac=(0.95, 0.99)))
    b = result_for(make_rows(n=8000, ft=2.2, gpu_frac=(0.95, 0.99), seed=3), ram_running_mts=5600)
    head, items, notes = summary.compare_verdict(a, b)
    # Without a saved goal the default (higher average FPS) decides
    assert head == "B is worse for a higher average FPS."
    assert items[0][0] == "worse" and summary.plain(items[0][1]).startswith("Average")
    assert ("-9.0%", True) in summary.runs(items[0][1])  # numbers are set in mono
    assert items and all(status == "worse" for status, _ in items)
    assert notes == []
    head, items, _ = summary.compare_verdict(b, a)
    assert head == "B is better for a higher average FPS."
    same = result_for(make_rows(n=8000, gpu_frac=(0.95, 0.99), seed=2))
    head, items, _ = summary.compare_verdict(a, same)
    assert head == "No clear change for a higher average FPS." and items[0][0] == "same"
    head, items, _ = summary.compare_verdict(a, b, goals.get("lows"))
    assert head == "B is worse for higher 1% lows."
    assert summary.plain(items[0][1]).startswith("1% low")
    short_cpu = result_for(make_rows(n=3000, gpu_frac=(0.3, 0.5)))
    _, _, notes = summary.compare_verdict(a, short_cpu)
    assert any("limit moved from the GPU to the CPU" in n for n in notes)
    assert any("Different lengths" in n for n in notes)
    assert summary.system_changes(a, b) == [("RAM speed", "6000 MT/s", "5600 MT/s")]
    assert summary.system_changes(a, a) == []


def test_small_helpers():
    assert summary.initials("cs2.exe") == "CS"
    assert summary.initials("DayZ_x64.exe") == "DA"
    assert summary.when("2026-11-25T22:34:02+01:00") == "25 Nov 22:34"
    assert summary.system_rows(["CPU: X (8C/16T)", "loose line"]) == [
        ("CPU", "X (8C/16T)"),
        ("", "loose line"),
    ]
    assert theme.mix("#FFFFFF", "#000000", 0.5) == "#808080"
    assert theme.mix("#F5C518", "#141413", 1.0) == "#F5C518"
    for name in ("dark", "light"):
        assert set(theme.PALETTES[name]) == set(theme.DARK)
    # the scope screen never changes with the mode
    for key in ("screen", "graticule", "ch1", "ch2", "ch3", "trace", "ref"):
        assert theme.LIGHT[key] == theme.DARK[key]


def test_scope_scales():
    instruments = pytest.importorskip("frametrace.instruments")
    assert instruments.nice_div(2.4) == 1
    assert instruments.nice_div(4.7) == 1.5
    assert instruments.nice_div(8.5) == 2.5  # the real CS2 run: a 10 ms screen, not 20
    assert instruments.nice_div(9.5) == 3
    assert instruments.nice_div(17.0) == 5
    assert instruments.nice_time_step(100) == 20
    assert instruments.nice_time_step(30) == 5
    # FPS screens: round labels, the same headroom as the frame-time screen
    assert instruments.nice_fps_div(60) == 20  # 0 to 80 FPS
    assert instruments.nice_fps_div(144) == 50  # a 144 FPS cap on a 200 FPS screen
    assert instruments.nice_fps_div(280) == 100
    assert instruments.nice_fps_div(540) == 200  # 800, not 700 with 175 FPS labels
    assert instruments.nice_fps_div(1200) == 400


def test_window_smoke(tk_root, tmp_path, monkeypatch):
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

    root_dir = tmp_path / "captures"
    for i, gpu in enumerate(((0.95, 0.99), (0.3, 0.5))):
        folder = root_dir / f"20261125-22{i}000-game"
        folder.mkdir(parents=True)
        rows = make_rows(n=4000, gpu_frac=gpu, seed=i)
        result = result_for(rows)
        result["capture"]["started"] = f"2026-11-25T22:{i}0:00+01:00"
        (folder / "result.json").write_text(json.dumps(result))
        trace.save(trace.build(rows), folder)

    app = gui.App(tk_root, captures_root=root_dir)
    tk_root.update()
    assert len(app.captures) == 2 and app.selected == [app.captures[0][0]]
    assert app.headline == "CPU-limited."  # newest first
    assert theme.untrack(app.status_word.cget("text")) == "SETUP"  # PresentMon missing
    assert not app.start_btn.enabled
    app.handle("trace", {"folder": app.selected[0], "trace": trace.load(app.selected[0])})
    tk_root.update()
    assert app.scope.find_all()  # something was drawn
    assert theme.untrack(app.scope_title.cget("text")).startswith("FPS AND FRAME TIME")
    assert "FPS/div" in app.scope_scale.cget("text")
    fps_chip = app.channel_chips["fps"][0]
    fps_chip.event_generate("<Button-1>")  # hide the FPS pane: title and scale follow
    assert not app.scope.split
    assert theme.untrack(app.scope_title.cget("text")) == "FRAME TIME"
    assert "FPS/div" not in app.scope_scale.cget("text")
    fps_chip.event_generate("<Button-1>")
    assert app.scope.split and "FPS/div" in app.scope_scale.cget("text")
    for _ in range(2):  # the header's scale follows every channel, not only FPS
        app.channel_chips["ch1"][0].event_generate("<Button-1>")
        assert app.scope_scale.cget("text") == app.scope.scale_text()
    # labels someone reads are text3 or stronger; text4 (2.9:1 on panels) is for disabled text
    for w in (app.count_label, app.col_value, app.col_delta_name, *app.tab_hint.winfo_children()):
        assert str(w.cget("fg")).lower() == app.t.c["text3"].lower()
    app.tabs.select("Report")
    assert app.shown_text == report.render(app.current_result())
    app.select(app.captures[1][0], add=True)
    assert app.tabs.current == "Compare" and "Frametrace compare" in app.shown_text
    tk_root.update()
    assert app.compare_scope is not None and app.page_compare.inner.winfo_children()
    for f in app.selected:
        app.handle("trace", {"folder": f, "trace": trace.load(f)})
    assert app.compare_scope.ref is not None and app.compare_scope.trace is not None
    app._compare_with(app.captures[0][0])  # the rows' context menu
    assert len(app.selected) == 2 and app.tabs.current == "Compare"
    app.select(app.captures[0][0], add=False)
    assert app.selected == [app.captures[0][0]]

    class Key:
        widget = tk_root

    app._key_move(Key, 1)  # Down arrow: next capture
    assert app.selected == [app.captures[1][0]]
    app.handle("system", {"info": fake_system()})
    assert "\n" in app.system_line() and "7800X3D" in app.system_line()
    app.toggle_theme()
    tk_root.update()
    assert (
        app.t.name == "light"
        and json.loads((tmp_path / "settings.json").read_text())["theme"] == "light"
    )
    # light mode: the primary button stays yellow under the pointer (brass under black text
    # read 2.1:1), and the rail's value column holds a value as printed, separator and all
    app.start_btn.set_enabled(True)
    app.start_btn._hover(True)
    assert app.start_btn.cget("bg").lower() == app.t.c["trace_hover"].lower() == "#f6cb33"
    app.start_btn._hover(False)
    value_w, _ = app._rail_widths()
    assert value_w >= app.t.fonts["mono_sm"].measure("1,021.8")
    # a note's lamp says how it went: a failure is never a green lamp
    app.show_note("Couldn't save 1 of 2.", "", level="error")
    lamps = [w for w in app.note.winfo_children()[0].winfo_children() if w.winfo_class() == "Frame"]
    assert lamps and lamps[0].cget("bg").lower() == app.t.c["error"].lower()
    app.theme_var.set("dark")  # the top bar's switch
    app.toggle_theme()
    assert app.t.name == "dark"
    app.on_close()


def test_hotkeys_in_prose_are_set_like_numbers():
    """F-keys and chords are Plex Mono like numbers; a lone capital or Ctrl+click isn't."""
    found = summary.number_runs("Press F10 to stop. Ctrl+G groups, Ctrl+Shift+F12 too.")
    assert [p for p, n in found if n] == ["F10", "Ctrl+G", "Ctrl+Shift+F12"]
    assert not [p for p, n in summary.number_runs("Ctrl+click A, then P95 and F1x") if n]
    # an F-key followed by a number is a name: the game F1 25 stays in the sans
    assert [p for p, n in summary.number_runs("F1 25 at 144 FPS. Press F1 to stop.") if n] == [
        "144 FPS",
        "F1",
    ]


def test_numbers_in_prose_are_found_with_their_units():
    nums = [
        p for p, is_num in summary.number_runs("RAM runs at 6000 MT/s (kit rated 6000).") if is_num
    ]
    assert nums == ["6000 MT/s", "6000"]
    text = "93% of frames. Median GPU busy 2.16 ms: about 1,462 FPS, ~200 or -3.8% and +0.12 pp."
    assert [p for p, n in summary.number_runs(text) if n] == [
        "93%",
        "2.16 ms",
        "1,462 FPS",
        "~200",
        "-3.8%",
        "+0.12 pp",
    ]
    # digits inside names stay in the sans, and a trailing comma is not part of a number
    names = "7800X3D DDR5 P95 SHA-256 2x build 26300, done"
    assert [p for p, n in summary.number_runs(names) if n] == ["26300"]
    assert "".join(p for p, _ in summary.number_runs(text)) == text
    assert summary.number_runs("B is `4.2%` faster") == summary.runs("B is `4.2%` faster")


def test_title_bar_colours():
    assert theme._colorref("#141413") == 0x131414
    assert theme._colorref("#F5C518") == 0x18C5F5
    theme.set_title_bar(None, True, theme.PALETTES["dark"])  # no-op off Windows


def test_display_scale_and_silk_tracking():
    assert theme.scale_for(96) == 1.0
    assert theme.scale_for(100) == 1.0  # Xvfb and some monitors report ~100 DPI
    assert theme.scale_for(120) == 1.25
    assert theme.scale_for(144) == 1.5
    assert theme.scale_for(400) == 3.0
    assert theme.track("CPU") == "C P U"
    assert theme.untrack(theme.track("1% LOW")) == "1% LOW"


def test_system_sections_split_settings():
    lines = [
        "CPU: AMD Ryzen 7 7800X3D 8-Core Processor (8C/16T)",
        (
            "Settings: power plan High performance | Game Mode on | HAGS ? | memory integrity off"
            " | windowed optimizations on"
        ),
    ]
    (hw_title, hw), (st_title, st) = summary.system_sections(lines)
    assert hw_title == "Hardware" and hw[0][0] == "CPU"
    assert st_title == "Windows settings"
    assert st == [
        ("Power plan", "High performance"),
        ("Game Mode", "on"),
        ("HAGS", "unknown"),
        ("Memory integrity", "off"),
        ("Windowed optimizations", "on"),
    ]
    assert summary.system_sections(["(system info not available)"]) == [
        ("Hardware", [("", "(system info not available)")])
    ]


def test_instruments_on_tk(tk_root):
    from frametrace import instruments
    from frametrace.instruments import RichText, Scope, ThinScrollbar

    t = theme.apply(tk_root, "dark")
    box = tk_root.nametowidget(".")
    rt = RichText(box, t, "word " * 60)
    rt.place(x=0, y=0, width=200)
    tk_root.update()
    rt._fit()
    assert int(rt.cget("height")) > 1  # wraps and grows
    assert "num" in rt.tag_names() and not rt.tag_ranges("num")
    rt.set("Median GPU busy 2.16 ms")
    assert rt.get(*rt.tag_ranges("num")) == "2.16 ms"  # number and unit stay together

    moved = []
    sb = ThinScrollbar(box, t, lambda *a: moved.append(a))
    sb.place(x=0, y=0, width=6, height=200)
    tk_root.update()
    sb.set(0.0, 1.0)
    assert not sb.needed and not sb.find_all()
    sb.set(0.25, 0.5)
    assert sb.needed and sb.find_all()

    rows = make_rows(n=6000, ft=2.0, spikes_every=1500)
    scope = Scope(box, t)
    scope.show(trace.build(rows, buckets=100))
    assert scope.scale_text().endswith(" s") and "ms/div" in scope.scale_text()
    assert scope.scale_text().startswith("150 FPS/div · ")  # FPS pane on: 500 FPS, 600 screen
    assert scope.has("ch1") and scope.has("ch2")
    for r in rows:
        r["ms_gpu_busy"] = None
    scope.show(trace.build(rows, buckets=100))
    assert not scope.has("ch2")

    # hitch markers: a dashed line per hitch while there are few, a rug on the top edge when
    # there are many, so a hitchy run doesn't hatch the trace
    def markers():
        lines = [i for i in scope.find_all() if scope.type(i) == "line"]
        dashed = [i for i in lines if scope.itemcget(i, "dash")]
        rug = [i for i in lines if scope.itemcget(i, "fill").lower() == t.c["hitch"].lower()]
        return len(dashed), len(rug)

    scope.place(x=0, y=0, width=800, height=300)
    tk_root.update()
    few = trace.build(make_rows(n=6000, ft=2.0, spikes_every=1500), buckets=100)
    scope.show(few)
    assert 0 < len(few.hitches) <= instruments.HITCH_TICKS
    assert markers() == (len(few.hitches), 0)
    many = trace.build(make_rows(n=6000, ft=2.0, spikes_every=100), buckets=100)
    scope.show(many)
    assert len(many.hitches) > instruments.HITCH_TICKS
    assert markers() == (0, len(many.hitches))

    # the split screen: FPS on top, frame time under it, one hitch marker down both
    def texts():
        return [scope.itemcget(i, "text") for i in scope.find_all() if scope.type(i) == "text"]

    scope.show(few)
    tk_root.update()
    assert "600 FPS" in texts() and "4 ms" in texts() and markers() == (len(few.hitches), 0)
    (fps_top, fps_bottom), (ft_top, ft_bottom) = scope.panes(scope.T, 300 - scope.B)
    assert fps_bottom < ft_top and ft_bottom - ft_top == pytest.approx(fps_bottom - fps_top)
    split_height = int(scope.cget("height"))
    # hiding FPS gives frame time the whole screen back, at the height it had before
    assert scope.toggle("fps") is False
    scope.place(x=0, y=0, width=800, height=int(scope.cget("height")))
    tk_root.update()
    assert int(scope.cget("height")) < split_height
    assert "FPS/div" not in scope.scale_text() and not any("FPS" in s for s in texts())
    assert scope.panes(0, 100) == (None, (0, 100)) and markers() == (len(few.hitches), 0)
    scope.toggle("fps")
    # the frame-time pane fits the channels that are on: with CH1 and CH3 hidden, GPU busy
    # gets the pane instead of the bottom of a screen sized for a band that isn't drawn
    wide = trace.build(make_rows(n=6000, ft=2.0, jitter=0.6), buckets=100)
    scope.show(wide)
    div_all = scope.scale()[0]
    scope.toggle("ch1")
    scope.toggle("ch3")
    assert scope.scale()[0] < div_all
    scope.toggle("ch2")  # nothing in the pane: it keeps CH1's screen
    assert scope.scale()[0] == div_all
    for key in ("ch1", "ch2", "ch3"):
        scope.toggle(key)
    # every axis label stays on the screen, "1600 FPS" included
    scope.place(x=0, y=0, width=800, height=split_height)
    scope.show(trace.build(make_rows(n=60000, ft=0.83), buckets=100))
    tk_root.update()
    assert "1600 FPS" in texts()
    assert all(scope.bbox(i)[0] >= 0 for i in scope.find_all() if scope.type(i) == "text")


def test_menu_dims_disabled_entries(tk_root):
    from frametrace import gui

    m = gui.Menu(tk_root, quiet="#66645e", tearoff=0)
    sub = gui.Menu(m, quiet="#66645e", tearoff=0)
    m.add_command(label="Bundle", state="disabled")
    m.add_command(label="Rename")
    m.add_separator()
    m.add_cascade(label="Move to", menu=sub)
    sub.add_command(label="Benchmark map", state="disabled")
    m.dim()  # what opening it does
    assert str(m.entrycget(0, "foreground")) == "#66645e"
    assert str(m.entrycget(1, "foreground")) == ""  # enabled entries keep the menu's colour
    assert str(sub.entrycget(0, "foreground")) == "#66645e"


def _saved_captures(root, n=3, apps=("cs2.exe", "cs2.exe", "DayZ_x64.exe")):
    folders = []
    for i in range(n):
        folder = root / f"20261126-14{i}000-game{i}"
        folder.mkdir(parents=True)
        rows = make_rows(n=3000, seed=i)
        for r in rows:
            r["app"] = apps[i]
        result = result_for(rows)
        result["capture"]["app"] = apps[i]
        result["capture"]["started"] = f"2026-11-26T14:{i}0:00+01:00"
        (folder / "result.json").write_text(json.dumps(result))
        folders.append(folder)
    return folders


def test_save_user_and_delete_capture(tmp_path):
    from frametrace import capture

    root = tmp_path / "captures"
    a, b, _ = _saved_captures(root)
    r = capture.save_user(a, label="  MSAA 2x  ", group="Tuning")
    assert r["user"] == {"label": "MSAA 2x", "group": "Tuning"}
    assert json.loads((a / "result.json").read_text())["user"]["label"] == "MSAA 2x"
    assert capture.save_user(a, label="")["user"] == {"group": "Tuning"}  # empty clears
    assert not (a / "result.json.tmp").exists()
    assert capture.delete_capture(b, root) in ("deleted", "recycled") and not b.exists()
    with pytest.raises(capture.CaptureError):  # only capture folders inside the root
        capture.delete_capture(tmp_path, root)
    with pytest.raises(capture.CaptureError):
        capture.delete_capture(root / "missing", root)


def test_rail_groups_by_user_group_then_game(tmp_path):
    from frametrace import capture

    root = tmp_path / "captures"
    folders = _saved_captures(root)
    capture.save_user(folders[0], group="MSAA tests", label="MSAA 2x")
    caps = capture.list_captures(root)  # newest first: game2 (DayZ), game1, game0
    groups = summary.rail_groups(caps)
    assert [(h, custom, len(rows)) for h, custom, rows in groups] == [
        ("DayZ_x64.exe", False, 1),
        ("cs2.exe", False, 1),
        ("MSAA tests", True, 1),
    ]
    labelled = groups[2][2][0][1]
    assert summary.title(labelled) == "MSAA 2x" and summary.rail_row(labelled)[1] == "MSAA 2x"
    assert summary.subtitle(labelled).startswith("cs2.exe ·")  # the game moves to the subtitle
    assert "Run: MSAA 2x" in report.render(labelled)
    assert '"MSAA 2x"' in report.compare(groups[1][2][0][1], labelled)


def test_window_organizes_captures(tk_root, tmp_path, monkeypatch):
    from frametrace import capture, gui, hotkey, presentmon, sysinfo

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
    root = tmp_path / "captures"
    folders = _saved_captures(root)
    answers = iter(["Particles low", "Benchmark map", "Map runs"])
    monkeypatch.setattr(gui.TextDialog, "ask", staticmethod(lambda *a, **k: next(answers)))

    app = gui.App(tk_root, captures_root=root)
    tk_root.update()
    app.rename_capture(folders[0])
    assert summary.label(app.result_for(folders[0])) == "Particles low"
    app.ask_group([folders[0], folders[1]])
    assert app.custom_groups() == ["Benchmark map"]
    assert {summary.group(r) for f, r in app.captures if f != folders[2]} == {"Benchmark map"}
    app.ask_group([folders[0], folders[1]], "Benchmark map")  # rename the group
    assert app.custom_groups() == ["Map runs"]
    app.toggle_group("Map runs")
    assert folders[0] not in app.rail_order and folders[2] in app.rail_order  # folded shut
    assert json.loads((tmp_path / "settings.json").read_text())["collapsed"] == ["Map runs"]
    app.toggle_group("Map runs")
    app.move_to_group([folders[1]], None)
    assert summary.group(app.result_for(folders[1])) is None

    app.ask_delete([folders[2]])
    assert app.confirm and app.confirm[0].startswith("Delete DayZ_x64.exe")
    app.cancel_confirm()
    assert app.confirm is None and folders[2].exists()
    app.ask_delete([folders[2]])
    app.confirm[1][0][1]()  # the banner's Delete button
    tk_root.update()
    assert not folders[2].exists() and len(app.captures) == 2
    assert folders[2] not in app.selected and app.selected
    assert capture.list_captures(root)[0][0] == folders[1]
    app.on_close()


def test_window_selects_many_rows(tk_root, tmp_path, monkeypatch):
    """Ctrl+click selects any number of rows; Ctrl+G, Delete, the menu and drag act on all."""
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
    root = tmp_path / "captures"
    folders = _saved_captures(root, 4, ("cs2.exe", "cs2.exe", "cs2.exe", "DayZ_x64.exe"))
    monkeypatch.setattr(gui.TextDialog, "ask", staticmethod(lambda *a, **k: "Mirage runs"))
    app = gui.App(tk_root, captures_root=root)
    tk_root.update()

    a, b, c, dayz = folders
    app.select(a, add=False)
    app.select(b, add=True)
    assert app.tabs.current == "Compare"  # two rows still compare
    app.select(c, add=True)
    app.select(dayz, add=True)
    assert app.selected == [a, b, c, dayz] and app.tabs.current == "Summary"
    app.select(dayz, add=True)  # Ctrl+click again takes it out
    assert app.selected == [a, b, c]

    class Key:
        widget = app.rail

    assert app._key_all(Key(), app.ask_group) == "break"  # Ctrl+G
    assert {summary.group(app.result_for(f)) for f in (a, b, c)} == {"Mirage runs"}
    assert summary.group(app.result_for(dayz)) is None
    app.selected = [a, b, c]
    app._save_user([a, b, c], benchmark="Mirage Benchmark")
    assert {summary.benchmark(app.result_for(f)) for f in (a, b, c)} == {"Mirage Benchmark"}

    rows = app.selected_rows()
    heading = next(h for h in app.feed if h.custom)
    dayz_row = app.setups[dayz]
    assert app._drop_many(("row", dayz_row, [])) is None  # another game: no bundle
    text, _ = app._drop_many(("row", app.setups[a], []))
    assert text.startswith("Bundle 3 with")
    app.bundle_many(rows)
    bundles = {(app.result_for(f).get("user") or {}).get("bundle") for f in (a, b, c)}
    assert len(bundles) == 1 and None not in bundles
    assert heading.title == "Mirage runs"

    app.select(dayz, add=True)
    app.selected = [k for k in app.selected]  # the bundle and DayZ
    assert set(app.selected_folders()) == {a, b, c, dayz}
    assert app._key_all(Key(), app.ask_delete) == "break"  # Delete asks for all of them
    assert app.confirm and "these 4 captures" in app.confirm[0]
    app.cancel_confirm()
    assert app._key_escape(Key()) == "break" and app.selected == [dayz]
    app.on_close()


def test_a_bundle_made_in_the_window_keeps_its_change_as_its_label(tk_root, tmp_path, monkeypatch):
    """Bundling two runs of one change saves the change as the bundle's label; a bundle the
    user named keeps its name."""
    from frametrace import capture, feed, gui, hotkey, presentmon, sysinfo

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
    root = tmp_path / "captures"
    folders = _saved_captures(root, 5, apps=("cs2.exe",) * 5)
    for f, msaa in zip(folders, ("4", "2", "2", "8", "8")):
        r = json.loads((f / "result.json").read_text())
        r["game_settings"] = {
            "reader": "Source 2 video config",
            "source": "cs2_video.txt",
            "settings": [["msaa_samples", msaa], ["videocfg_shadow_quality", "1"]],
        }
        (f / "result.json").write_text(json.dumps(r))
    base, m1, m2, n1, n2 = folders
    capture.save_user(n1, label="MSAA 8x")

    app = gui.App(tk_root, captures_root=root)
    monkeypatch.setattr(app, "kick_share", lambda: None)
    tk_root.update()
    app.bundle_rows(app.setups[m2], app.setups[m1])
    assert {summary.label(app.result_for(f)) for f in (m1, m2)} == {"msaa_samples 4 → 2"}
    bundle = app.setup_for(feed.bundle_key(m1, m1.name))
    assert bundle.kind == "settings" and bundle.name == "msaa_samples 4 → 2"
    assert app.selected == [bundle.key]
    app.bundle_many([app.setups[n1], app.setups[n2]])
    assert summary.label(app.result_for(n1)) == "MSAA 8x"  # the user's name stays
    assert summary.label(app.result_for(n2)) is None
    assert summary.label(app.result_for(base)) is None  # never bundled
    app.on_close()


def test_window_shares_a_compared_bundle_as_its_runs(tk_root, tmp_path, monkeypatch):
    """Compare a bundle with a run: the noted pair carries the bundle's runs and id."""
    from frametrace import capture, feed, gui, hotkey, presentmon, share, sysinfo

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
    (tmp_path / "settings.json").write_text(
        json.dumps({"share": True, "share_version": share.CONSENT_VERSION})
    )
    monkeypatch.setattr(hotkey, "HotkeyListener", Listener)
    monkeypatch.setattr(sysinfo, "collect", fake_system)
    monkeypatch.setattr(presentmon, "find_presentmon", not_found)
    root = tmp_path / "captures"
    f0, f1, f2 = _saved_captures(root, apps=("cs2.exe",) * 3)
    for f in (f0, f1):
        capture.save_user(f, bundle=f1.name)

    app = gui.App(tk_root, captures_root=root)
    app.sharer = share.Sharer(tmp_path / "shared.json", "https://inbox/fn", lambda *a: (500, b""))
    monkeypatch.setattr(app, "kick_share", lambda: None)
    tk_root.update()
    app.selected = [feed.bundle_key(f0, f1.name), f2]
    (fa, _), (fb, _) = app.compare_pair()
    assert (fa, fb) == (f1, f2)
    app.note_comparison(fa, fb)
    pairs = app.sharer.state["pairs"]
    key = f"bundle.{f1.name}~{f2.name}"
    assert list(pairs) == [key]
    assert pairs[key]["a_runs"] == [str(f0), str(f1)] and "b_runs" not in pairs[key]
    app.on_close()


def test_compare_warns_about_two_scenes_and_doesnt_share_them(tk_root, tmp_path, monkeypatch):
    """Runs of two benchmarks: Compare's note is a warning lamp and says it isn't shared."""
    from frametrace import capture, gui, hotkey, instruments, presentmon, share, sysinfo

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
    (tmp_path / "settings.json").write_text(
        json.dumps({"share": True, "share_version": share.CONSENT_VERSION})
    )
    monkeypatch.setattr(hotkey, "HotkeyListener", Listener)
    monkeypatch.setattr(sysinfo, "collect", fake_system)
    monkeypatch.setattr(presentmon, "find_presentmon", not_found)
    root = tmp_path / "captures"
    f0, f1 = _saved_captures(root, 2, apps=("cs2.exe",) * 2)
    capture.save_user(f0, benchmark="Mirage Benchmark")
    capture.save_user(f1, benchmark="Dust Benchmark")

    app = gui.App(tk_root, captures_root=root)
    app.sharer = share.Sharer(tmp_path / "shared.json", "https://inbox/fn", lambda *a: (500, b""))
    monkeypatch.setattr(app, "kick_share", lambda: None)
    tk_root.update()
    app.select(f0, add=False)
    app.select(f1, add=True)
    tk_root.update()
    assert app.tabs.current == "Compare"

    def walk(w):
        yield w
        for c in w.winfo_children():
            yield from walk(c)

    t = app.t
    notes = [
        w for w in walk(app.root) if isinstance(w, instruments.RichText)
        and w.get("1.0", "end").startswith("Different benchmarks")
    ]  # fmt: skip
    assert len(notes) == 1
    text = notes[0].get("1.0", "end").strip()
    assert text.endswith("Compare runs of the same scene. Not shared as a comparison.")
    lamp = next(w for w in notes[0].master.winfo_children() if isinstance(w, instruments.Lamp))
    assert lamp.cget("bg").upper() == t.c["warning"].upper()
    assert len(app.sharer.state["pairs"]) == 1  # noted when Compare opened
    ok = b'{"ok": true, "changed": true, "csv_upload": null}'
    app.sharer.transport = lambda *a: (200, ok)
    out = app.sharer.sync([(f, app.result_for(f)) for f in (f0, f1)])
    assert (out.sent, out.skipped, out.error) == (2, 1, None)  # the captures, not the pair
    app.on_close()


def test_focus_rings_show_on_tabs_and_the_primary_button(tk_root):
    """Seen on Windows: Tk draws no ring on a label, and an accent ring on the yellow primary
    button is the button's own colour. Tabs ring a frame; the primary rings in text1."""
    from frametrace.instruments import FlatButton, Tabs

    for mode in ("dark", "light"):
        t = theme.apply(tk_root, mode)
        tabs = Tabs(tk_root, t, ["Summary", "Report"], lambda _n: None)
        tabs.pack()
        for name, ring in tabs.rings.items():
            assert ring.winfo_class() == "Frame" and str(ring.cget("takefocus")) == "1"
            assert int(ring.cget("highlightthickness")) == 1
            assert tabs.tabs[name][0].master is ring
        tabs.set_disabled("Report", True)
        assert str(tabs.rings["Report"].cget("takefocus")) == "0"
        primary = FlatButton(tk_root, t, "Start capture", lambda: None, "primary")
        assert primary.cget("highlightcolor").upper() == t.c["text1"].upper()
        assert primary.cget("highlightcolor").upper() != primary.cget("bg").upper()
        ghost = FlatButton(tk_root, t, "Open folder", lambda: None, "ghost")
        assert ghost.cget("highlightcolor").upper() == t.c["accent"].upper()
        for w in (tabs, primary, ghost):
            w.destroy()


def test_the_rail_foot_shows_the_contributor_id_with_sharing_off(tk_root, tmp_path, monkeypatch):
    """Sharing off: the ID is still there; a click copies it and opens the contributor list.
    With something shared, it opens the contributor's own page."""
    import tkinter as tk
    import webbrowser

    from frametrace import gui, hotkey, presentmon, share, sysinfo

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
    (tmp_path / "settings.json").write_text(json.dumps({"share": False}))
    monkeypatch.setattr(hotkey, "HotkeyListener", Listener)
    monkeypatch.setattr(sysinfo, "collect", fake_system)
    monkeypatch.setattr(presentmon, "find_presentmon", not_found)
    opened: list[str] = []
    monkeypatch.setattr(webbrowser, "open", opened.append)

    app = gui.App(tk_root, captures_root=tmp_path / "captures")
    app.sharer = share.Sharer(
        tmp_path / "shared.json", "https://inbox/fn", lambda *a: pytest.fail("no request")
    )
    app._render_foot()
    tk_root.update()
    key = app.sharer.contributor

    def texts(w):
        out = [w.cget("text")] if isinstance(w, tk.Label) else []
        for child in w.winfo_children():
            out += texts(child)
        return out

    foot = texts(app.foot)
    assert "Contributor ID" in foot and key in foot
    assert app.sharer.state["install"] not in foot  # the install ID deletes data: never shown

    app.open_contributor()
    assert opened == [share.CONTRIBUTORS_URL]
    assert tk_root.clipboard_get() == key
    assert texts(app.note) == ["Nothing is shared under this ID. ID copied.", key]

    app.sharer.state["captures"]["20261201-120000-cs2"] = {"sha": "ab", "csv": "sent"}
    app.open_contributor()
    assert opened[-1] == share.contributor_url(key)
    app.on_close()


def test_window_shows_runs_saved_elsewhere_without_moving_the_selection(
    tk_root, tmp_path, monkeypatch
):
    """An extension run from the command line saves to the same folder: the rail picks it up
    within a couple of seconds, and a label changed elsewhere too."""
    import shutil

    from frametrace import capture, gui, hotkey, presentmon, sysinfo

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
    root = tmp_path / "captures"
    f0, f1, f2 = _saved_captures(root)
    spare = tmp_path / "spare"
    shutil.move(str(f2), spare)  # saved "later", by another process
    app = gui.App(tk_root, captures_root=root)
    tk_root.update()
    app.select(f0, add=False)
    assert {f for f, _ in app.captures} == {f0, f1}
    app.watch_captures()  # nothing new: no refresh
    shutil.move(str(spare), f2)
    app.captures_checked = 0.0
    app.watch_captures()
    assert {f for f, _ in app.captures} == {f0, f1, f2}
    assert app.selected == [f0]  # the new run doesn't take the selection
    capture.save_user(f1, label="From the command line")
    app.captures_checked = 0.0
    app.watch_captures()
    assert dict(app.captures)[f1]["user"]["label"] == "From the command line"
    app.on_close()


def test_captures_signature_sees_new_changed_and_removed_runs(tmp_path):
    from frametrace import capture

    root = tmp_path / "captures"
    assert capture.captures_signature(root) == ()  # no folder yet
    a, b, _ = _saved_captures(root)
    (root / "half-written").mkdir()  # no result.json yet: not a run
    sig = capture.captures_signature(root)
    assert [name for name, *_ in sig] == sorted(f.name for f in root.iterdir())[:3]
    capture.save_user(a, label="x" * 20)
    assert capture.captures_signature(root) != sig
    sig = capture.captures_signature(root)
    (b / "result.json").unlink()
    assert len(capture.captures_signature(root)) == len(sig) - 1


def test_report_lists_the_scene_s_sections():
    from frametrace import report

    r = {"sections": [
        {"id": "1", "name": "long_sightlines", "start_s": 1.5, "end_s": 26.5, "frames": 16900,
         "avg_fps": 677.9, "p1_fps": 210.3, "p01_fps": 150.2, "p99_ms": 4.75, "spikes": 3,
         "gpu_pct": 47.0, "cpu_pct": 53.0},
        {"id": "2", "name": "empty", "start_s": 30, "end_s": 40, "frames": 0},
    ]}  # fmt: skip
    lines = report.section_lines(r)
    assert lines[1] == "## Sections (the parts of the scene, measured on their own)"
    assert lines[2].startswith("1 long_sightlines (25.0 s): average 677.9 FPS | P1 210.3")
    assert "GPU-limited 47%, CPU-limited 53%" in lines[2] and len(lines) == 3
    assert report.section_lines({}) == []
