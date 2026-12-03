"""Extensions: the manifest, install and run, the host's files, logs and marked captures."""

from __future__ import annotations

import json
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest

from frametrace import analyze, capture, clock, columns, extension, game, process
from frametrace.extension import ExtensionError, Host, Manifest, Section, Window

MANIFEST = {
    "id": "demo-ext",
    "name": "Demo",
    "version": "0.1.0",
    "purpose": "Tests the extension API.",
    "access": "writes demo.cfg",
    "games": ["game.exe"],
}


def write_ext(folder: Path, code: str, **manifest) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / extension.MANIFEST).write_text(json.dumps({**MANIFEST, **manifest}))
    (folder / "__init__.py").write_text(textwrap.dedent(code))
    return folder


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "ROOT", tmp_path / "extensions")
    monkeypatch.setattr(extension, "DATA_ROOT", tmp_path / "extension-data")
    monkeypatch.setattr(extension, "APP_DIR", tmp_path)
    return tmp_path


# --- manifest, install, run -------------------------------------------------------------------


def test_manifest_checks(tmp_path):
    good = write_ext(tmp_path / "a", "def run(host, argv): return 0\n")
    m = Manifest.read(good)
    assert (m.id, m.games, m.api) == ("demo-ext", ["game.exe"], extension.API_VERSION)
    for bad, says in (
        ({"id": "Bad Id"}, "Extension id"),
        ({"access": ""}, "missing access"),
        ({"api": extension.API_VERSION + 1}, "needs extension API"),
        ({"api": "one"}, "api is a whole number"),
        ({"min_frametrace": "99.0"}, "needs Frametrace 99.0"),
        ({"games": "cs2.exe"}, "games is a list"),
    ):
        write_ext(tmp_path / "b", "", **bad)
        with pytest.raises(ExtensionError, match=says):
            Manifest.read(tmp_path / "b")
    (tmp_path / "c").mkdir()
    with pytest.raises(ExtensionError, match="No readable"):
        Manifest.read(tmp_path / "c")


def test_install_list_run_remove(dirs, tmp_path):
    cfg = tmp_path / "demo.cfg"
    cfg.write_text('"video.cfg"\n{\n\t"setting.a"\t\t"1"\n}\n')
    src = write_ext(
        tmp_path / "clone",
        f"""
        from pathlib import Path
        from . import helper

        def run(host, argv):
            host.say("hello " + " ".join(argv))
            cfg = Path({str(cfg)!r})
            host.backup(cfg)
            host.edit_keyvalues(cfg, {{"setting.a": helper.VALUE}})
            assert '"setting.a"\\t\\t"2"' in cfg.read_text()
            return 3
        """,
    )
    (src / "helper.py").write_text("VALUE = '2'\n")
    (src / ".git").mkdir()
    m = extension.install(src)
    assert m.id == "demo-ext"
    installed = extension.discover()
    assert [i.manifest.id for i in installed] == ["demo-ext"]
    assert not (installed[0].folder / ".git").exists()  # the clone's history stays behind

    said: list[str] = []
    assert extension.run("demo-ext", ["a", "b"], say=said.append) == 3
    assert said == ["hello a b"]
    assert '"setting.a"\t\t"1"' in cfg.read_text()  # put back when the run ended

    assert extension.remove("demo-ext") == []
    assert extension.discover() == []
    with pytest.raises(ExtensionError, match="No extension"):
        extension.find("demo-ext")


def test_a_crashed_run_is_put_back_on_the_next(dirs, tmp_path):
    cfg = tmp_path / "demo.cfg"
    cfg.write_text('"v"\n{\n\t"k"\t\t"1"\n}\n')
    new = tmp_path / "made.cfg"
    host = Host(Manifest(**MANIFEST), say=lambda t: None)
    host.backup(cfg)
    host.backup(new)  # didn't exist: restore removes it
    host.edit_keyvalues(cfg, {"k": "9"})
    new.write_text("x")
    host.backup(cfg)  # a second backup keeps the first copy
    # the process dies here: nothing restores. The next run does, before the extension starts.
    write_ext(dirs / "extensions" / "demo-ext", "def run(host, argv): return 0\n")
    said: list[str] = []
    assert extension.run("demo-ext", [], say=said.append) == 0
    assert said == ["Put back 2 file(s) an earlier run left changed."]
    assert '"k"\t\t"1"' in cfg.read_text() and not new.exists()
    assert Host(Manifest(**MANIFEST)).restore() == []


def test_windows_stays_awake_while_an_extension_runs(dirs, monkeypatch):
    """An unattended plan (Auto CS2 Benchmark for a working day, Melvin 2026-12-03) needs the
    PC and the game's window on: no sleep, no display off, until the run ends, also when it's
    stopped."""
    from frametrace import process

    calls: list[int] = []
    monkeypatch.setattr(process, "_execution_state", lambda f: calls.append(f) or True)
    code = "def run(host, argv):\n    host.say(str(len(CALLS)))\n    return 0\n"
    write_ext(dirs / "extensions" / "demo-ext", code.replace("CALLS", "__import__('frametrace')"
              ".process._calls"))  # fmt: skip
    monkeypatch.setattr(process, "_calls", calls, raising=False)
    said: list[str] = []
    assert extension.run("demo-ext", [], say=said.append) == 0
    awake = process.ES_CONTINUOUS | process.ES_SYSTEM_REQUIRED | process.ES_DISPLAY_REQUIRED
    assert said == ["1"]  # on while it ran
    assert calls == [awake, process.ES_CONTINUOUS]  # and let go after
    write_ext(dirs / "extensions" / "demo-ext", "def run(h, a):\n    raise KeyboardInterrupt\n")
    calls.clear()
    assert extension.run("demo-ext", []) == 130
    assert calls == [awake, process.ES_CONTINUOUS]


def test_keep_awake_does_nothing_off_windows(monkeypatch):
    from frametrace import process

    monkeypatch.setattr(process.sys, "platform", "linux")
    with process.keep_awake() as on:
        assert on is False


def test_changing_a_file_needs_a_backup(dirs, tmp_path):
    cfg = tmp_path / "demo.cfg"
    cfg.write_text('"v"\n{\n}\n')
    with pytest.raises(ExtensionError, match="Back up"):
        Host(Manifest(**MANIFEST)).edit_keyvalues(cfg, {"k": "1"})


def test_stop_and_load_errors(dirs):
    write_ext(
        dirs / "extensions" / "demo-ext", "def run(host, argv):\n    raise KeyboardInterrupt\n"
    )
    said: list[str] = []
    assert extension.run("demo-ext", [], say=said.append) == 130
    assert said == ["Stopped."]
    write_ext(dirs / "extensions" / "demo-ext", "x = 1\n")
    with pytest.raises(ExtensionError, match="no run"):
        extension.run("demo-ext", [])
    write_ext(dirs / "extensions" / "demo-ext", "import not_a_module_anywhere\n")
    with pytest.raises(ExtensionError, match="failed to load"):
        extension.run("demo-ext", [])


def test_bundle_and_user_fields(dirs, tmp_path):
    folders = []
    for name in ("20261202-031000-cs2", "20261202-030000-cs2"):
        f = tmp_path / "captures" / name
        f.mkdir(parents=True)
        (f / "result.json").write_text(json.dumps({"capture": {}}))
        folders.append(f)
    host = Host(Manifest(**MANIFEST))
    assert host.bundle(folders, label="Repeat") == "20261202-030000-cs2"  # the oldest run's
    for f in folders:
        user = json.loads((f / "result.json").read_text())["user"]
        assert user == {"bundle": "20261202-030000-cs2", "label": "Repeat"}
    with pytest.raises(ExtensionError, match="Not a user field"):
        host.save_user(folders, advice="x")


def test_goal_follows_the_window(dirs):
    host = Host(Manifest(**MANIFEST))
    assert host.goal()[0] == "avg_fps" or host.goal()[1] is None
    (dirs / "settings.json").write_text(json.dumps({"goal": "target", "target_fps": "144"}))
    assert host.goal() == ("target", 144)


# --- logs ---------------------------------------------------------------------------------------


def test_log_tail_follows_appends_truncation_and_a_new_file(tmp_path):
    log = tmp_path / "console.log"
    log.write_bytes(b"old line\n")
    tail = extension.LogTail(log)
    assert tail.next_line(0.05) is None  # only what's added from now on
    with open(log, "ab") as f:
        f.write(b"FRAMETRACE a=1\nhalf")
    before = clock.now()
    line = tail.next_line(1)
    assert line.text == "FRAMETRACE a=1" and line.t >= before
    assert tail.next_line(0.05) is None  # the half line waits for its end
    with open(log, "ab") as f:
        f.write(b" done\r\n")
    assert tail.next_line(1).text == "half done"
    log.write_bytes(b"new\n")  # truncated by the game's next start
    assert tail.next_line(1).text == "new"
    log.unlink()
    assert tail.next_line(0.05) is None
    log.write_bytes(b"recreated and longer than before\n")
    assert tail.next_line(1).text == "recreated and longer than before"


def test_log_tail_stops_with_the_run(tmp_path):
    stopping = threading.Event()
    tail = extension.LogTail(tmp_path / "missing.log", stopping)
    stopping.set()
    with pytest.raises(extension.Stopped):
        tail.next_line(5)


# --- KeyValues and Steam --------------------------------------------------------------------


def test_edit_keyvalues_keeps_the_layout():
    text = '"video.cfg"\r\n{\r\n\t"Version"\t\t"16"\r\n\t"setting.msaa_samples"\t\t"4"\r\n}\r\n'
    out = game.edit_keyvalues(text, {"setting.msaa_samples": "2", "setting.new": 'a"b'})
    assert out == (
        '"video.cfg"\r\n{\r\n\t"Version"\t\t"16"\r\n\t"setting.msaa_samples"\t\t"2"\r\n'
        '\t"setting.new"\t\t"a\\"b"\r\n}\r\n'
    )
    assert game.parse_keyvalues(out)["video.cfg"]["setting.msaa_samples"] == "2"
    with pytest.raises(ValueError):
        game.edit_keyvalues("no block", {"k": "v"})


def test_steam_app_dir_reads_every_library(tmp_path):
    steam, lib = tmp_path / "Steam", tmp_path / "Games"
    (steam / "steamapps").mkdir(parents=True)
    (lib / "steamapps" / "common" / "Counter-Strike Global Offensive").mkdir(parents=True)
    libraries = "".join(
        f'\t"{i}"\n\t{{\n\t\t"path"\t\t"{p.as_posix()}"\n\t}}\n' for i, p in enumerate((steam, lib))
    )
    (steam / "steamapps" / "libraryfolders.vdf").write_text(
        f'"libraryfolders"\n{{\n{libraries}}}\n'
    )
    (lib / "steamapps" / "appmanifest_730.acf").write_text(
        '"AppState"\n{\n\t"appid"\t\t"730"\n\t"installdir"\t\t"Counter-Strike Global Offensive"\n}\n'
    )
    assert (
        game.steam_app_dir("730", steam) == lib / "steamapps/common/Counter-Strike Global Offensive"
    )
    assert game.steam_app_dir("570", steam) is None


# --- marked captures ----------------------------------------------------------------------------

QPC_HEADER = (
    "Application,ProcessID,SwapChainAddress,PresentRuntime,SyncInterval,PresentFlags,"
    "AllowsTearing,PresentMode,TimeInQPC,MsBetweenPresents,MsBetweenDisplayChange,CPUStartQPC,"
    "MsBetweenAppStart,MsCPUBusy,MsCPUWait,MsGPUBusy"
)


def test_qpc_csv_becomes_milliseconds(tmp_path):
    src, dst = tmp_path / "pm.csv", tmp_path / "out.csv"
    rows = [
        f"gé.exe,1,0x1,DXGI,0,0,1,Hardware: Independent Flip,{q},4,4,{q - 5},4,3,1,3.5"
        for q in (1_000_050, 1_000_000, 1_040_000)
    ]
    src.write_text("﻿" + QPC_HEADER + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    assert columns.qpc_to_ms(src, dst, 10_000_000) == 1_000_000  # the earliest frame
    cmap, frames = columns.read_frames(dst)
    assert cmap.headers[cmap.index["time_s"]] == "TimeInMs"
    assert [round(r["time_s"], 6) for r in frames] == [0.000005, 0.0, 0.004]
    assert frames[0]["app"] == "gé.exe"
    assert "CPUStartTimeInMs" in dst.read_text(encoding="utf-8")
    plain = tmp_path / "plain.csv"
    plain.write_text("Application,TimeInMs\ng.exe,1\n")
    assert columns.qpc_to_ms(plain, tmp_path / "x.csv", 10_000_000) is None


def test_section_stats():
    rows = [{"time_s": i * 0.004, "ms_between_presents": 4.0, "ms_frame_time": 4.0,
             "ms_gpu_busy": 3.8} for i in range(2000)]  # fmt: skip
    a, b = analyze.section_stats(rows, [("1", "first", 0, 4), ("2", "empty", 20, 30)])
    assert a["frames"] > 900 and a["avg_fps"] == pytest.approx(250) and a["gpu_pct"] > 90
    assert b == {"id": "2", "name": "empty", "start_s": 20, "end_s": 30, "frames": 0}


FAKE_QPC_PRESENTMON = """\
import sys, time
from pathlib import Path
args = sys.argv[1:]
stop = Path(__file__).with_name("stop")
if "--terminate_existing_session" in args:
    stop.write_text("x"); sys.exit(0)
assert "--qpc_time" in args and "Frametrace-extension" in args
out = Path(args[args.index("--output_file") + 1])
stop.unlink(missing_ok=True)
header = HEADER
def ticks():
    return time.perf_counter_ns() * 10_000_000 // 1_000_000_000
with open(out, "w", encoding="utf-8") as f:
    f.write(header + "\\n")
    last = ticks()
    while not stop.exists():
        now = ticks()
        while last + 40_000 <= now:  # a 4 ms frame
            last += 40_000
            f.write(f"game.exe,42,0x1,DXGI,0,0,1,Hardware: Independent Flip,{last},4,4,{last - 9000},4,3.6,0.4,3.9\\n")
        f.flush()
        time.sleep(0.01)
""".replace("HEADER", repr(QPC_HEADER))


@pytest.mark.skipif(sys.platform == "win32", reason="the fake PresentMon is a POSIX script")
def test_marked_capture_keeps_only_the_window(dirs, tmp_path, monkeypatch):
    exe = tmp_path / "fake_presentmon"
    exe.write_text(f"#!{sys.executable}\n" + FAKE_QPC_PRESENTMON)
    exe.chmod(0o755)
    monkeypatch.setattr(
        process,
        "get_foreground_process",
        lambda: process.ForegroundProcess(42, "/games/game.exe", "Game"),
    )
    host = Host(
        Manifest(**MANIFEST),
        captures_root=tmp_path / "captures",
        presentmon_path=str(exe),
    )
    monkeypatch.setattr(capture.sysinfo, "collect", lambda: capture.sysinfo.SystemInfo())
    cap = host.capture("game.exe", benchmark="Demo scene v1")
    cap.start()
    assert cap.recording
    time.sleep(0.4)
    t0 = host.clock()
    time.sleep(0.5)
    t1 = host.clock()
    time.sleep(0.5)
    t2 = host.clock()
    time.sleep(0.3)
    sections = [Section("1", "a", t0, t1), Section("2", "b", t1, t2)]
    folder, result = cap.finish(Window(t0, t2, sections))
    start, end = result["capture"]["window_s"]
    assert end - start == pytest.approx(1.0, abs=0.02)
    assert result["analysis"]["stats"]["duration_s"] == pytest.approx(1.0, abs=0.03)
    assert result["analysis"]["skipped_start_s"] == 0
    assert [s["name"] for s in result["sections"]] == ["a", "b"]
    assert all(s["frames"] > 100 and s["avg_fps"] == pytest.approx(250, rel=0.02)
               for s in result["sections"])  # fmt: skip
    assert result["capture"]["measured_s"] == pytest.approx(1.0, abs=0.02)
    assert result["capture"]["extension"] == "demo-ext 0.1.0"
    assert result["user"] == {"benchmark": "Demo scene v1"}
    header = (folder / "presentmon.csv").read_text(encoding="utf-8").splitlines()[0]
    assert "TimeInMs" in header and "QPC" not in header  # saved like any other capture

    cap2 = host.capture("game.exe")
    cap2.start()
    time.sleep(0.2)
    cap2.discard()
    assert len(list((tmp_path / "captures").iterdir())) == 1  # the discarded run left nothing


@pytest.mark.skipif(sys.platform == "win32", reason="the fake PresentMon is a POSIX script")
def test_a_run_that_fails_mid_recording_stops_it(dirs, tmp_path, monkeypatch):
    exe = tmp_path / "fake_presentmon"
    exe.write_text(f"#!{sys.executable}\n" + FAKE_QPC_PRESENTMON)
    exe.chmod(0o755)
    monkeypatch.setattr(capture.sysinfo, "collect", lambda: capture.sysinfo.SystemInfo())
    write_ext(
        dirs / "extensions" / "demo-ext",
        """
        import time

        def run(host, argv):
            host.capture("game.exe").start()
            time.sleep(0.2)
            raise KeyboardInterrupt  # Ctrl+C mid-recording, before discard()
        """,
    )
    started: list = []
    real_start = capture.Recorder.start
    monkeypatch.setattr(
        capture.Recorder, "start", lambda self, s: (started.append(self), real_start(self, s))[1]
    )
    code = extension.run(
        "demo-ext",
        [],
        say=lambda t: None,
        captures_root=tmp_path / "captures",
        presentmon_path=str(exe),
    )
    assert code == 130
    assert started and started[0].state == "idle"  # PresentMon was stopped, not left running
    assert not any((tmp_path / "captures").glob("*"))  # and the partial run was deleted


def test_a_window_needs_counter_times(tmp_path):
    csv_path = tmp_path / "presentmon.csv"
    csv_path.write_text("Application,TimeInMs\n")
    rec = capture.Recorder(Path("pm"), lambda k, p: None, root=tmp_path)
    ctx = {"csv": csv_path, "settings": capture.CaptureSettings(marked=True),
           "window": Window(1, 2)}  # fmt: skip
    with pytest.raises(capture.CaptureError, match="performance-counter"):
        rec._analyze(ctx, 1.0, "test")


def test_only_the_sections_are_measured_joined_end_to_end():
    origin = 1000.0  # the CSV's first frame on the capture clock
    rows = [{"time_s": i * 0.004, "ms_between_presents": 4.0} for i in range(5000)]  # 20 s
    rows[1500]["ms_between_presents"] = 80.0  # a camera cut's hitch at 6 s, between sections
    window = Window(origin + 2, origin + 18, [
        Section("1", "a", origin + 2, origin + 5),
        Section("2", "b", origin + 8, origin + 12),
        Section("3", "c", origin + 12, origin + 18),
    ])  # fmt: skip
    measured, span, sections = capture._cut(rows, window, origin, "game.exe")
    assert span == (2, 18)
    assert measured[-1]["time_s"] < 13.0 and all(r["ms_between_presents"] == 4.0 for r in measured)
    assert [(s["start_s"], s["end_s"]) for s in sections] == [(0, 3), (6, 10), (10, 16)]
    assert sum(s["frames"] for s in sections) == len(measured) - 3  # each skips its first frame
    with pytest.raises(capture.CaptureError, match="overlap"):
        capture._cut(rows, Window(origin + 2, origin + 18, [
            Section("1", "a", origin + 2, origin + 9), Section("2", "b", origin + 8, origin + 12),
        ]), origin, "game.exe")  # fmt: skip
    with pytest.raises(capture.CaptureError, match="outside"):
        capture._cut(rows, Window(origin + 2, origin + 5, [Section("1", "a", origin + 1, origin + 5)]),
                     origin, "game.exe")  # fmt: skip
    whole, _, none = capture._cut(rows, Window(origin + 2, origin + 18), origin, "game.exe")
    assert none == [] and max(r["ms_between_presents"] for r in whole) == 80.0


def test_tasklist_output_in_the_console_code_page_is_read(monkeypatch):
    """tasklist groups digits with byte 0xFF on a Swedish locale (cp850's no-break space), which
    isn't UTF-8: Python 3.15 reads command output as UTF-8, so this failed on the dev PC."""
    line = b'"cs2.exe","18312","Console","1","1\xff254\xff332 K"\r\n"cs2.exe","20","Console","1","9 K"\r\n'
    script = f"import sys; sys.stdout.buffer.write({line!r})"
    monkeypatch.setattr(extension, "_NO_WINDOW", 0)
    out = extension._quiet([sys.executable, "-c", script])
    assert "�" in out or "\xff" in out  # read, whatever the platform's default encoding
    assert extension._pids(out, "CS2.EXE") == [18312, 20]
    assert extension._pids(out, "steam.exe") == []
    assert extension._quiet(["no-such-command-anywhere"]) == ""


def test_foreground_is_the_front_window_s_image_name(dirs, monkeypatch):
    from frametrace import process

    host = Host(Manifest(**MANIFEST), say=lambda _: None)
    fg = process.ForegroundProcess(pid=7, exe=r"C:\Games\game\bin\win64\cs2.exe", window_title="")
    monkeypatch.setattr(process, "get_foreground_process", lambda: fg)
    assert host.foreground() == "cs2.exe"
    monkeypatch.setattr(process, "get_foreground_process", lambda: None)
    assert host.foreground() is None
    blind = process.ForegroundProcess(pid=7, exe=None, window_title="")  # a protected process
    monkeypatch.setattr(process, "get_foreground_process", lambda: blind)
    assert host.foreground() is None


@pytest.mark.skipif(sys.platform == "win32", reason="the fake PresentMon is a POSIX script")
def test_runs_stop_as_they_end_and_are_analyzed_later_with_the_game_s_report(
    dirs, tmp_path, monkeypatch
):
    """One game, several runs: each recording stops as its run ends and the next starts at once;
    they're analyzed after the game has closed. The game's own report on a run is saved with it,
    with PresentMon over the same seconds."""
    exe = tmp_path / "fake_presentmon"
    exe.write_text(f"#!{sys.executable}\n" + FAKE_QPC_PRESENTMON)
    exe.chmod(0o755)
    monkeypatch.setattr(capture.sysinfo, "collect", lambda: capture.sysinfo.SystemInfo())
    host = Host(Manifest(**MANIFEST), captures_root=tmp_path / "captures",
                presentmon_path=str(exe))  # fmt: skip
    runs = []
    for _ in range(2):
        cap = host.capture("game.exe", benchmark="Demo scene v2")
        cap.start()
        time.sleep(0.3)
        t0 = host.clock()
        time.sleep(0.6)
        t1 = host.clock()
        time.sleep(0.3)
        cap.stop()  # quick: the next run's recording can start right away
        assert cap.stopped and not cap.recording
        runs.append((cap, Window(t0, t1, [Section("1", "a", t0, t1)]), t0 - 0.2, t1))
        time.sleep(0.8)  # each recording gets its own folder (named to the second)
    results = []
    for cap, window, a, b in runs:
        report = {"source": "Demo profiler", "avg_fps": 251.0, "p1_fps": 240.0, "frames": 200,
                  "span": [a, b], "flag": True, "nested": {"x": 1}, "huge": "x" * 500,
                  "timings": [{"name": "FrameTotal", "avg_ms": 3.98, "p99_ms": 4.2},
                              {"avg_ms": 1.0}, "junk"]}  # fmt: skip
        results.append(cap.finish(window, game_report=report)[1])
    for r in results:
        g = r["game_report"]
        assert g["source"] == "Demo profiler" and g["avg_fps"] == 251.0
        assert "flag" not in g and "nested" not in g and "huge" not in g  # only plain values
        assert g["timings"] == [{"name": "FrameTotal", "avg_ms": 3.98, "p99_ms": 4.2}]
        pm = g["presentmon"]
        assert pm["avg_fps"] == pytest.approx(250, rel=0.02) and pm["covers_span"]
        assert g["span_s"][1] - g["span_s"][0] == pytest.approx(0.8, abs=0.05)
        assert r["sections"][0]["avg_fps"] == pytest.approx(250, rel=0.02)
    assert len(list((tmp_path / "captures").iterdir())) == 2
    assert "## The game's own report (Demo profiler, 1 s)" in report_text(tmp_path)


def report_text(tmp_path):
    return "\n".join(f.read_text(encoding="utf-8")
                     for f in sorted((tmp_path / "captures").glob("*/report.md")))  # fmt: skip


def test_a_game_report_without_a_usable_span_has_no_presentmon_side():
    rows = [{"time_s": i * 0.004, "ms_between_presents": 4.0} for i in range(1000)]
    g = capture._game_report(rows, {"source": "x", "span": [100.0, 90.0]}, 0.0)
    assert g == {"source": "x"}
    g = capture._game_report(rows, {"source": "x", "span": [2.0, 10.0]}, 0.0)
    assert g["presentmon"]["covers_span"] is False  # the recording ends at 4 s
    assert capture._game_report(rows, None, 0.0) is None
    assert capture._game_report(rows, {"span": [0, 1]}, None) is None  # no counter times


def test_focus_picks_the_game_s_main_window(dirs, monkeypatch):
    from frametrace import process

    windows = [  # (hwnd, pid, visible, owned), front to back
        (11, 7, True, False),  # another program
        (12, 42, False, False),  # the game's hidden window
        (13, 42, True, True),  # the game's dialog (owned)
        (14, 42, True, False),  # the game's main window
        (15, 42, True, False),  # a second one further back
    ]
    assert process.main_window([42], windows) == 14
    assert process.main_window([99], windows) is None
    assert process.main_window([], windows) is None
    if sys.platform != "win32":
        assert process.bring_to_front([42]) is False and process.top_level_windows() == []
    assert process.bring_to_front([]) is False

    host = Host(Manifest(**MANIFEST), say=lambda _: None)
    seen = []
    monkeypatch.setattr(host, "running", lambda name: [42] if name == "cs2.exe" else [])
    monkeypatch.setattr(process, "bring_to_front", lambda pids: seen.append(pids) or True)
    assert host.focus("cs2.exe") is True and seen == [[42]]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' window manager")
def test_focus_finds_and_activates_a_real_window(tmp_path):
    """On a real Windows desktop (CI's windows-latest): another process's Tk window is found
    through EnumWindows, and activating it either works or says it didn't, without errors."""
    import subprocess

    from frametrace import process

    code = (
        "import tkinter as t; r = t.Tk(); r.title('frametrace focus'); "
        "r.after(20000, r.destroy); r.mainloop()"
    )
    child = subprocess.Popen([sys.executable, "-c", code])
    try:
        hwnd = None
        for _ in range(100):  # Tk's window appears within a few seconds
            hwnd = process.main_window([child.pid], process.top_level_windows())
            if hwnd:
                break
            time.sleep(0.1)
        assert hwnd, "the child's window wasn't listed"
        ok = process.bring_to_front([child.pid])
        assert isinstance(ok, bool)
        if ok:
            fg = process.get_foreground_process()
            assert fg is not None and fg.pid == child.pid
    finally:
        child.kill()
        child.wait(10)


# --- preview ----------------------------------------------------------------------------------


def _inst(folder: Path) -> extension.Installed:
    return extension.Installed(folder, Manifest.read(folder))


def test_preview_is_the_extension_s_own_and_optional(tmp_path):
    plain = write_ext(tmp_path / "plain", "def run(host, argv): return 0\n")
    assert extension.preview(_inst(plain), ["--runs", "3"]) is None
    code = """
        def run(host, argv):
            return 0

        def preview(look, argv):
            assert isinstance(look, LOOKUPS)  # finds and reads, nothing a Host could change
            assert not hasattr(look, "edit_keyvalues") and not hasattr(look, "steam_launch")
            return ["plan " + " ".join(argv)] + ["x" * 400] * 20
    """.replace("LOOKUPS", "__import__('frametrace.extension').extension.Lookups")
    folder = write_ext(tmp_path / "planner", code, id="planner-ext")
    lines = extension.preview(_inst(folder), ["--runs", "3"])
    assert lines[0] == "plan --runs 3"
    assert len(lines) == extension.PREVIEW_LINES and len(lines[1]) == 300
    one = write_ext(tmp_path / "one", 'def run(h, a): return 0\ndef preview(l, a): return "one"\n',
                    id="one-ext")  # fmt: skip
    assert extension.preview(_inst(one), []) == ["one"]  # a string is one line


def test_preview_loads_an_updated_extension_afresh(tmp_path):
    """The window keeps an extension's module for its preview; an update in the Market (a new
    version) loads it again, submodules too, so neither the preview nor the run is stale."""
    folder = write_ext(
        tmp_path / "ext",
        "from . import helper\ndef run(h, a): return 0\ndef preview(l, a): return helper.WORD\n",
        version="1.0.0",
    )
    (folder / "helper.py").write_text('WORD = "old"\n')
    assert extension.preview(_inst(folder), []) == ["old"]
    (folder / "helper.py").write_text('WORD = "newer"\n')  # another size: the .pyc can't pass
    write_ext(folder, "from . import helper\ndef run(h, a): return 0\n"
                      "def preview(l, a): return helper.WORD\n", version="1.1.0")  # fmt: skip
    assert extension.preview(_inst(folder), []) == ["newer"]
    assert extension.load(_inst(folder)).helper.WORD == "newer"
