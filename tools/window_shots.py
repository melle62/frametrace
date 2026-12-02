"""Screenshots of the Frametrace window with synthetic demo captures (README, design review).

Builds a throwaway captures folder with deterministic captures shaped like real runs (a CS2
benchmark map with Reflex off and on, a 200 FPS cap, a CPU-limited game, a short capture
without GPU columns), opens the real window on it with PresentMon and the hotkey stubbed
out, and saves one PNG per view. Nothing on your PC is read or changed.

    # Windows (needs `pip install pillow` for the screen grab): the README images come from here
    python tools/window_shots.py shots
    python tools/window_shots.py docs/images --readme

    # Linux (ImageMagick's `import` grabs the screen; -dpi 144 renders at 150 %). Linux Tk can't
    # load Plex Medium and SemiBold, so those roles fall back: fine for a layout check, not for
    # images anyone publishes
    xvfb-run -s "-screen 0 1600x1000x24" python tools/window_shots.py shots --allow-fallback

It registers the bundled IBM Plex first, as `python -m frametrace` does, prints the face each
type role resolves to, and stops when a role falls back (unless --allow-fallback).
"""

from __future__ import annotations

import argparse
import json
import math
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import tkinter as tk

from frametrace import (
    analyze,
    game,
    gamesettings,
    goals,
    gui,
    hotkey,
    presentmon,
    report,
    share,
    sysinfo,
    testqueue,
    theme,
    trace,
    tweaks,
)

W, H = 1200, 820
README_H = 960  # the README's window: verdict, readouts and the whole scope (FPS over frame time)
RAIL = 320  # the rail's default width on a 1600 px screen: shots don't depend on the screen


# --- demo data --------------------------------------------------------------------------------


def demo_system(ram_mts: int = 5600) -> sysinfo.SystemInfo:
    """The developer's PC from the handover: 7800X3D, RTX 4070 Ti SUPER, DDR5, 280 Hz OLED."""
    si = sysinfo.SystemInfo(os_build="26300.7171", os_release="26H2")
    sysinfo.apply_hardware(
        si,
        {
            "os": {"Caption": "Microsoft Windows 11 Home"},
            "cpu": {
                "Name": "AMD Ryzen 7 7800X3D 8-Core Processor",
                "NumberOfCores": 8,
                "NumberOfLogicalProcessors": 16,
            },
            "gpu": {
                "Name": "NVIDIA GeForce RTX 4070 Ti SUPER",
                "DriverVersion": "32.0.16.2140",
                "AdapterCompatibility": "NVIDIA",
            },
            "ram": [
                {
                    "Capacity": 17179869184,
                    "Speed": 4800,
                    "ConfiguredClockSpeed": ram_mts,
                    "SMBIOSMemoryType": 34,
                    "PartNumber": "CMH32GX5M2B5600Z36",
                }
            ]
            * 2,
            "board": {
                "Manufacturer": "ASUSTeK COMPUTER INC.",
                "Product": "TUF GAMING B650-PLUS WIFI",
            },
            "bios": {"SMBIOSBIOSVersion": "3287", "ReleaseDate": "2025-08-12"},
            "vbs_services": [0, 2],
        },
    )
    si.power_plan, si.game_mode, si.hags, si.windowed_optimizations = "Balanced", True, None, True
    si.displays = [
        sysinfo.Display("XG27AQWMG", 2560, 1440, 280, 280, True),
        sysinfo.Display("Portrait", 1080, 1920, 260, 260, False),
    ]
    return si


def frames(
    seed: int,
    seconds: float,
    base_ms: float,
    gpu_share: float,
    cpu_ms: float,
    cap_fps: float | None = None,
    latency_ms: float | None = None,
    hitches: tuple[tuple[float, float], ...] = (),
    gpu_columns: bool = True,
    app: str = "cs2.exe",
) -> list[dict]:
    """A capture with scene changes (slow waves), noise, rare spikes and a few hitches."""
    rnd = random.Random(seed)
    rows, t = [], 0.0
    pending = sorted(hitches)
    while t < seconds:
        scene = (
            1 + 0.18 * math.sin(t / 7.3) + 0.1 * math.sin(t / 2.1 + 1.3)
            + 0.14 * math.exp(-(((t - 38) / 6) ** 2)) - 0.2 * math.exp(-(((t - 91) / 3) ** 2))
        )  # fmt: skip
        gpu = max(0.3, base_ms * gpu_share * scene + rnd.gauss(0, 0.05 * base_ms))
        cpu = max(0.3, cpu_ms * (1 + 0.12 * math.sin(t / 5.1)) + rnd.gauss(0, 0.04 * cpu_ms))
        ft = max(gpu / 0.97, cpu) + abs(rnd.gauss(0, 0.015 * base_ms))
        if cap_fps:
            ft = max(ft, 1000 / cap_fps * (1 + rnd.gauss(0, 0.004)))
        if rnd.random() < 0.006:
            ft += rnd.uniform(0.3, 0.8) * base_ms  # visible in the band, not a hitch
        if pending and t >= pending[0][0]:
            ft = pending.pop(0)[1]
        rows.append(
            {
                "app": app, "pid": 7, "swapchain": "0x1", "runtime": "DXGI",
                "present_mode": "Hardware: Independent Flip", "allows_tearing": 1,
                "sync_interval": 0, "time_s": t, "ms_between_presents": ft, "ms_frame_time": ft,
                "ms_cpu_busy": min(cpu, ft), "ms_cpu_wait": max(0.0, ft - cpu) * 0.1,
                "ms_gpu_busy": gpu if gpu_columns else None, "ms_between_display_change": ft,
                "ms_pc_latency": (
                    max(2.0, latency_ms * scene * rnd.lognormvariate(0, 0.18)) if latency_ms else None
                ),
            }
        )  # fmt: skip
        t += ft / 1000
    return rows


CS2 = game.GameInfo(
    exe="cs2.exe", name="Counter-Strike 2", name_source="steam", store="Steam", store_id="730",
    build="20864571", engine="Source 2", version="1.41.1.6",
)  # fmt: skip
CS2_VIDEO = [
    ("defaultres", "2560"), ("defaultresheight", "1440"), ("fullscreen", "1"),
    ("mat_vsync", "0"), ("msaa_samples", "4"), ("r_csgo_cmaa_enable", "0"),
    ("videocfg_shadow_quality", "2"), ("videocfg_dynamic_shadows", "1"),
    ("videocfg_texture_detail", "1"), ("r_texturefilteringquality", "5"),
    ("shaderquality", "0"), ("videocfg_particle_detail", "1"), ("videocfg_ao_detail", "0"),
    ("videocfg_hdr_detail", "3"), ("videocfg_fsr_detail", "0"), ("r_low_latency", "1"),
]  # fmt: skip


def cs2_settings(**changes) -> gamesettings.GameSettings:
    return gamesettings.GameSettings(
        "Source 2 video config",
        r"C:\Program Files (x86)\Steam\userdata\<account>\730\local\cfg\cs2_video.txt",
        [(k, changes.get(k, v)) for k, v in CS2_VIDEO],
    )


def write_capture(
    root: Path,
    name: str,
    started: str,
    rows: list[dict],
    ram_mts=5600,
    settings=None,
    goal=None,
    user=None,
) -> None:
    app = rows[0]["app"]
    info = CS2 if app == "cs2.exe" else game.GameInfo(exe=app)
    if app == "DayZ_x64.exe":
        info = game.GameInfo(exe=app, name="DayZ", name_source="version info", engine=None)
    result = report.build_result(
        analyze.analyze(rows, app, 7),
        demo_system(ram_mts),
        {"reason": "hotkey", "started": started, "requested_s": None},
        game=info,
        settings=settings,
        goal=goal,
    )
    if user:
        result["user"] = user
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "result.json").write_text(json.dumps(result), encoding="utf-8")
    tr = trace.build(rows)
    if tr:
        trace.save(tr, folder)


def demo_captures(root: Path) -> None:
    """CS2 benchmark runs as a tuning session in a "Benchmark map" group: a base run three times,
    bundled by the user (one hitchy, left out of the bundle's numbers) and made the session's
    baseline, then one change per run bound to it, the last one run twice and bundled, and a
    newer run not bound yet; a capped run of another length under the game; DayZ; a short
    FH6."""
    hitches = ((23.0, 9.6), (61.4, 14.8), (84.2, 11.2))
    hitchy = tuple((0.5 + i * 0.19, 9.5) for i in range(500))  # ~1.2% of frames: the 1% low
    lows = {"key": "lows"}
    base = "20261126-2230-cs2"  # the bundle the base runs were dragged into, and the baseline
    msaa = "20261126-2246-cs2"
    group = "Benchmark map"  # a group with a baseline layer and a newer run outside it
    write_capture(
        root, "20261126-2254-cs2", "2026-11-26T22:54:00+01:00",
        frames(10, 100, 2.05, 0.94, 1.0, latency_ms=6.3),
        settings=cs2_settings(videocfg_shadow_quality="1", msaa_samples="2",
                              videocfg_ao_detail="1"),
        goal=lows, user={"group": group},
    )  # fmt: skip
    write_capture(
        root, "20261126-2250-cs2", "2026-11-26T22:50:00+01:00",
        frames(9, 100, 2.13, 0.94, 1.0, latency_ms=6.4),
        settings=cs2_settings(videocfg_shadow_quality="1", msaa_samples="2"), goal=lows,
        user={"bundle": msaa, "group": group, "baseline": base},
    )  # fmt: skip
    write_capture(
        root, "20261126-2246-cs2", "2026-11-26T22:46:00+01:00",
        frames(8, 100, 2.12, 0.94, 1.0, latency_ms=6.4, hitches=hitches[:1]),
        settings=cs2_settings(videocfg_shadow_quality="1", msaa_samples="2"), goal=lows,
        user={"bundle": msaa, "group": group, "baseline": base},
    )  # fmt: skip
    write_capture(
        root, "20261126-2241-cs2", "2026-11-26T22:41:00+01:00",
        frames(1, 100, 2.31, 0.94, 1.0, latency_ms=6.6, hitches=hitches),
        settings=cs2_settings(videocfg_shadow_quality="1"), goal=lows,
        user={"group": group, "label": "Shadows medium, MSAA 4x, FSR off, Reflex on + boost",
              "baseline": base},
    )  # fmt: skip
    write_capture(
        root, "20261126-2237-cs2", "2026-11-26T22:37:00+01:00",
        frames(7, 100, 2.28, 0.94, 1.0, latency_ms=7.0, hitches=hitchy),
        settings=cs2_settings(), goal=lows,
        user={"bundle": base, "group": group, "baseline": base},
    )  # fmt: skip
    write_capture(
        root, "20261126-2234-cs2", "2026-11-26T22:34:00+01:00",
        frames(6, 100, 2.28, 0.94, 1.0, latency_ms=7.0, hitches=hitches[2:]),
        settings=cs2_settings(), goal=lows,
        user={"bundle": base, "group": group, "baseline": base},
    )  # fmt: skip
    write_capture(
        root, "20261126-2230-cs2", "2026-11-26T22:30:00+01:00",
        frames(2, 100, 2.28, 0.94, 1.0, latency_ms=7.1, hitches=hitches[1:]),
        settings=cs2_settings(), goal=lows,
        user={"label": "Baseline", "bundle": base, "group": group, "baseline": base},
    )  # fmt: skip
    write_capture(
        root, "20261126-2211-cs2", "2026-11-26T22:11:00+01:00",
        frames(3, 60, 2.3, 0.5, 1.0, cap_fps=200),
        settings=cs2_settings(), goal={"key": "target", "target_fps": 200},
    )  # fmt: skip
    write_capture(
        root, "20261126-2140-dayz", "2026-11-26T21:40:00+01:00",
        frames(4, 60, 7.4, 0.45, 7.1, hitches=((14.0, 31.0), (47.5, 26.0)), app="DayZ_x64.exe"),
    )  # fmt: skip
    write_capture(
        root, "20261126-2120-fh6", "2026-11-26T21:20:00+01:00",
        frames(5, 9, 3.0, 0.9, 1.4, gpu_columns=False, app="ForzaHorizon6.exe"),
    )  # fmt: skip


# --- window -----------------------------------------------------------------------------------


class _Listener:
    def __init__(self, key, cb):
        self.hotkey = key

    def start_and_wait(self):
        return None

    def is_alive(self):
        return True

    def stop(self):
        pass


class _Recording:
    state, length_s, exe = "recording", 30, None

    def elapsed(self) -> float:
        return 12.4


def demo_tweaks() -> dict[str, str]:
    """A PC as the System tweaks page reads it: mostly Windows' defaults, a few tweaks on, one
    the PC lacks, one waiting for a restart, one Frametrace can't read without admin rights.
    DEMO_PC has 16 GB, so memory compression reads "not for this PC"."""
    states = {tw.id: tweaks.OFF for tw in tweaks.CATALOG}
    states.update(
        power_plan_high=tweaks.ON, hags=tweaks.ON, game_mode=tweaks.ON, core_parking=tweaks.ON,
        windowed_optimizations=tweaks.ON, system_responsiveness=tweaks.CUSTOM,
        mpo=tweaks.PENDING, dynamic_tick=tweaks.UNKNOWN, print_spooler=tweaks.MISSING,
    )  # fmt: skip
    return states


DEMO_PC = tweaks.Machine(
    x3d_dual=False, hybrid=False, laptop=False, ram_gb=16, ssd=True, build=26100
)
DEMO_X3D = tweaks.Machine(
    x3d_dual=True, hybrid=False, laptop=False, ram_gb=64, ssd=True, build=26100, gpus=2
)
DEMO_X3D_CHECK = [  # what tweaks.x3d_check says on a two-CCD X3D PC that needs one fix
    (False, ("The power plan is High performance. The driver parks the second CCD only on "
             "Balanced: restore Frametrace's power tweaks, or pick Balanced in Power Options.")),
    (True, "Game Mode is on, so Windows tells the driver when a game runs."),
    (None, "Frametrace couldn't tell whether Xbox Game Bar is installed."),
    (True, "AMD's 3D V-Cache Performance Optimizer service is running."),
]  # fmt: skip
DEMO_EXE = (
    r"C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive"
    r"\game\bin\win64\cs2.exe"
)


def _no_real_tweaks(tmp: Path) -> None:
    """Screenshots never read or change the PC's tweaks: a demo store and fake states."""
    tweaks.STORE_PATH = tmp / "tweaks.json"
    testqueue.QUEUE_PATH = tmp / "queue.json"
    testqueue.RESULTS_PATH = tmp / "tweak-results.json"
    hw = {"cpu": "AMD Ryzen 7 7800X3D 8-Core Processor", "gpu": "NVIDIA GeForce RTX 4070 Ti SUPER"}
    testqueue.remember(
        {
            "core_parking": testqueue.entry(
                testqueue.QUICK, 5, "Core parking default → off", "better",
                "Timer wake-up delay, 99th percentile 61 → 40 µs (−34%, better)", hw,
            ),
            "min_processor_state": testqueue.entry(
                testqueue.QUICK, 5, "Minimum processor state default → 100%", "same",
                "no clear change", hw,
            ),
        }
    )  # fmt: skip
    tweaks.probe = demo_tweaks
    tweaks.detect = lambda: DEMO_PC

    def refuse(*_a, **_k):
        raise RuntimeError("window_shots never switches a tweak")

    tweaks.run = tweaks.run_elevated = tweaks.execute = refuse
    tweaks.PRESETS = (  # demo presets: the real ones come from Melvin's queue runs
        tweaks.Preset(
            "demo_steady", "Steadier frame times", "lows",
            ("core_parking", "timer_global", "system_responsiveness"),
            "Demo: the line that says what the runs showed, on which PC, game and scene.",
        ),
        tweaks.Preset(
            "demo_quiet", "Quieter background", None,
            ("background_apps", "game_capture", "memory_compression"),
            "Demo: a preset for every goal has no goal tag.",
        ),
    )  # fmt: skip
    saved = {"power:x": {"scheme": tweaks.BALANCED, "ac": 10}}
    store = {"applied": {"core_parking": {"at": 1.0, "saved": saved, "made": [], "on": True}}}
    tweaks.STORE_PATH.write_text(json.dumps({"version": 1, **store}), encoding="utf-8")


def grab(root: tk.Tk, path: Path) -> None:
    for _ in range(8):
        root.update()
    w, h = root.winfo_width(), root.winfo_height()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    if shutil.which("import") and sys.platform != "win32":
        crop = f"{w}x{h}+{x}+{y}"
        subprocess.run(["import", "-window", "root", "-crop", crop, str(path)], check=True)
    else:
        from PIL import ImageGrab

        ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(path)
    print("wrote", path)


def _offline(method, url, body, ctype):
    """Sharing in screenshots never reaches the server."""
    return 200, b'{"ok": true, "changed": true, "csv_upload": null}'


DEMO_INSTALL = "5c0ffee0-a11d-4b0b-8f00-0123456789ab"  # not a real install


def open_window(
    theme_name: str, captures: Path, setup_missing=False, sharing="off", height: int = H
):
    """sharing: "off" (said no), "ask" (not asked yet: the consent banner) or "on"."""
    tmp = Path(tempfile.mkdtemp())
    gui.SETTINGS_PATH = tmp / "settings.json"
    settings = {"theme": theme_name, "share": {"off": False, "ask": None, "on": True}[sharing]}
    if sharing == "on":
        settings["share_version"] = share.CONSENT_VERSION
    gui.SETTINGS_PATH.write_text(json.dumps(settings), encoding="utf-8")
    share.STATE_PATH = tmp / "shared.json"
    # a fixed install, so the rail's Contributor ID is the same in every image
    share.STATE_PATH.write_text(json.dumps({"install": DEMO_INSTALL}), encoding="utf-8")
    share.request = _offline
    _no_real_tweaks(tmp)
    hotkey.HotkeyListener = _Listener
    sysinfo.collect = demo_system
    sysinfo.refresh_settings = lambda s: s
    if setup_missing:

        def missing():
            raise presentmon.PresentMonNotFound("demo")

        presentmon.find_presentmon = missing
    else:
        presentmon.find_presentmon = lambda: Path("PresentMon-2.6.0-x64.exe")
        presentmon.identify = lambda exe: "2.6.0"
        presentmon.can_trace = lambda: (True, "")
    # the rail's default is a fifth of the screen: the same shots on any monitor
    gui.App.default_rail_width = lambda self: RAIL
    root = tk.Tk()
    app = gui.App(root, captures_root=captures)
    root.geometry(f"{theme.px(W)}x{theme.px(height)}+0+0")
    app.handle("system", {"info": demo_system()})
    for folder, _ in app.captures:  # traces load on threads in the app; here, at once
        app.handle("trace", {"folder": folder, "trace": trace.load(folder)})
    return root, app


def _shoot_and_close(root: tk.Tk, path: Path) -> None:
    """Screenshot an open dialog, then close it: its toplevel is destroyed, which cancels it.
    (An Escape sent to the focused widget didn't always reach the dialog, so the run waited
    for a hand to close it: design audit S4-16.)"""
    grab(root, path)
    for w in root.winfo_children():
        if isinstance(w, tk.Toplevel):
            w.destroy()


def shots(out: Path, themes: list[str], readme: bool) -> None:
    out.mkdir(parents=True, exist_ok=True)
    data = Path(tempfile.mkdtemp()) / "captures"
    demo_captures(data)
    empty = Path(tempfile.mkdtemp()) / "captures"
    empty.mkdir()
    for name in themes:
        root, app = open_window(name, data, height=README_H if readme else H)
        if readme:
            grab(root, out / f"window-{name}.png")
            app.on_close()
            continue
        grab(root, out / f"{name}-summary.png")
        app.toggle_capture_settings()  # the recording settings unfolded
        grab(root, out / f"{name}-recording-settings.png")
        app.toggle_capture_settings()
        app.page_summary.canvas.yview_moveto(1.0)
        grab(root, out / f"{name}-summary-bottom.png")
        app.page_summary.canvas.yview_moveto(0.0)
        for tab in ("Report", "Game", "System"):
            app.tabs.select(tab)
            grab(root, out / f"{name}-{tab.lower()}.png")
        app.tabs.select("Summary")
        rows = list(app.rail_order)  # one per setup, newest first
        newest, msaa, shadows, base, capped, dayz, fh6 = rows
        app.select(msaa, add=False)  # bound to the baseline: Compare shows it against it
        app.tabs.select("Compare")
        grab(root, out / f"{name}-baseline-compare.png")
        app.tabs.select("Summary")
        app.select(newest, add=False)
        layer = app.setup_for(base).layer
        app.drag = {"key": newest, "x": 0, "y": 0, "moving": True, "lit": None}
        target = next(v for v in app.drop_targets.values() if v[0] == "baseline")
        app._light(target)  # dragging the newest run onto the baseline's header
        app._show_drag_hint(app.drop_action(newest, target)[0])
        grab(root, out / f"{name}-drag-baseline.png")
        app.drag = None
        app.toggle_layer(layer.id)
        grab(root, out / f"{name}-baseline-folded.png")
        app.toggle_layer(layer.id)
        app.open_profile(gui.LAYER_PAGE + layer.id)  # the header's click: the session's page
        grab(root, out / f"{name}-baseline-page.png")
        size = root.geometry().split("+")[0]
        root.geometry("900x820")  # a narrow window: the table's rows go two lines each
        for _ in range(6):
            root.update()
        grab(root, out / f"{name}-baseline-page-narrow.png")
        app.select(msaa, add=False)
        for _ in range(6):
            root.update()
        grab(root, out / f"{name}-summary-narrow.png")
        root.geometry(size)
        for _ in range(6):
            root.update()
        app.select(base, add=False)
        grab(root, out / f"{name}-bundle.png")
        app.page_summary.canvas.yview_moveto(1.0)
        grab(root, out / f"{name}-bundle-bottom.png")
        app.page_summary.canvas.yview_moveto(0.0)
        bundle = app.setup_for(base)
        app.toggle_bundle(app.setup_for(msaa).bundle)  # open both: their runs as a tree
        app.toggle_bundle(bundle.bundle)
        grab(root, out / f"{name}-bundle-open.png")
        app.set_rail_width(440)  # dragged wider: long names on one line
        grab(root, out / f"{name}-rail-wide.png")
        app.set_rail_width(None)
        app.select(bundle.children[0].key, add=False)
        grab(root, out / f"{name}-bundle-run.png")
        app.select(shadows, add=False)
        bundle = app.setup_for(base)  # the list was drawn again: a new row object
        app.drag = {"key": shadows, "x": 0, "y": 0, "moving": True, "lit": None}
        target = next(v for v in app.drop_targets.values() if v[0] == "row" and v[1] is bundle)
        app._light(target)  # dragging a run onto the bundle
        app._show_drag_hint(app.drop_action(shadows, target)[0])
        grab(root, out / f"{name}-drag.png")
        app.drag = None
        app.toggle_bundle(bundle.bundle)
        app.toggle_bundle(app.setup_for(msaa).bundle)
        app.select(shadows, add=False)
        app.select(msaa, add=True)
        grab(root, out / f"{name}-compare.png")
        app.page_compare.canvas.yview_moveto(1.0)
        grab(root, out / f"{name}-compare-bottom.png")
        app.open_profile("group:Benchmark map")
        grab(root, out / f"{name}-profile.png")
        app.page_profile.canvas.yview_moveto(1.0)
        grab(root, out / f"{name}-profile-bottom.png")
        for folder, tag in ((capped, "capped"), (dayz, "cpu"), (fh6, "no-gpu")):
            app.select(folder, add=False)
            grab(root, out / f"{name}-{tag}.png")
        app.ask_delete([dayz])
        grab(root, out / f"{name}-confirm-delete.png")
        app.cancel_confirm()
        app.toggle_group("Benchmark map")
        grab(root, out / f"{name}-group-folded.png")
        app.toggle_group("Benchmark map")
        root.after(400, _shoot_and_close, root, out / f"{name}-rename-dialog.png")
        app.rename_capture(msaa)
        app.select(dayz, add=False)
        app.tabs.select("Game")
        grab(root, out / f"{name}-game-unread.png")
        app.tabs.select("Summary")
        app.goal_var.set(goals.GOALS["target"].label)
        app.target_var.set("144")
        app.apply_goal()
        grab(root, out / f"{name}-goal-target.png")
        app.goal_var.set(goals.GOALS["avg_fps"].label)
        app.target_var.set("")
        app.apply_goal()
        app.open_tweaks()  # the System tweaks page, from the top bar
        for _ in range(100):
            root.after(20)
            root.update()
            while not app.events.empty():
                app.handle(*app.events.get())
            if app.tweak_states is not None:
                break
        grab(root, out / f"{name}-tweaks.png")
        app.page_tweaks.canvas.yview_moveto(0.6)  # Memory: a tweak not for DEMO_PC
        grab(root, out / f"{name}-tweaks-gated.png")
        app.page_tweaks.canvas.yview_moveto(1.0)
        grab(root, out / f"{name}-tweaks-bottom.png")
        # a two-CCD X3D PC with a captured game: the X3D check, then the per-game tweaks
        app.tweak_machine, app.x3d_status = DEMO_X3D, DEMO_X3D_CHECK
        app.game_paths = lambda: [("Counter-Strike 2", DEMO_EXE)]
        app.tweak_states = {
            **demo_tweaks(), f"game_fso@{DEMO_EXE}": tweaks.OFF, f"game_gpu@{DEMO_EXE}": tweaks.ON
        }
        app.render_main()
        app.page_tweaks.canvas.yview_moveto(0.0)
        grab(root, out / f"{name}-tweaks-x3d.png")
        app.page_tweaks.canvas.yview_moveto(1.0)
        grab(root, out / f"{name}-tweaks-games.png")
        app.tweak_machine, app.x3d_status, app.tweak_states = DEMO_PC, None, demo_tweaks()
        del app.game_paths
        app.render_main()
        app.page_tweaks.canvas.yview_moveto(0.0)
        app.settings["test_queue"] = True  # Melvin's view: the test queue and tick boxes
        app.render_main()
        grab(root, out / f"{name}-tweaks-dev.png")
        states = demo_tweaks()
        q = testqueue.Queue.plan(
            ["core_parking", "timer_global", "memory_compression"], states, 3, "Benchmark map"
        )
        q.steps[0].runs, q.steps[1].runs = ["a", "b", "c"], ["d", "e", "f"]
        q.at, q.steps[2].switched = 2, True  # the second tweak, switched: Windows restarts
        app.tweak_queue, app.tweak_states = q, {**states, "timer_global": tweaks.PENDING}
        app.render_main()
        grab(root, out / f"{name}-tweaks-queue-restart.png")
        q.steps[2].runs = ["g"]
        app.tweak_states = {**states, "timer_global": tweaks.ON}
        app.queue_note = (
            "That run didn't count: it is tagged Dust; the queue records Benchmark map."
        )
        app.render_main()
        grab(root, out / f"{name}-tweaks-queue.png")

        # the quick test: running, then finished with results
        app.queue_note = None

        def result(wake, work=1.02, pace=0.41):
            return {"metrics": {"sleep_mean": 1.02, "sleep_p99": 1.09, "wake_p50": wake * 0.6,
                                "wake_p99": wake, "work_p50": work, "pace_p99": pace}}  # fmt: skip

        q = testqueue.Queue.plan(
            ["core_parking", "timer_global", "page_combining", "background_apps"], states, 3,
            "", mode=testqueue.QUICK,
        )  # fmt: skip
        q.steps[0].tests = [result(62), result(60), result(61)]
        q.steps[1].tests = [result(41), result(43), result(40)]
        q.at, q.steps[2].switched = 2, True
        app.tweak_queue, app.tweak_states = q, {**states, "timer_global": tweaks.ON}
        app.tweak_busy = q.instruction(testqueue.TEST, None, "F10")
        app.render_main()
        grab(root, out / f"{name}-tweaks-quick.png")
        app.tweak_busy = None
        q.steps[2].tests = [result(60, 1.02, 0.30), result(61, 1.01, 0.29), result(62, 1.0, 0.31)]
        q.steps[3].tests = [result(61, 1.10), result(62, 1.11), result(60, 1.12)]
        q.steps[4].tests = [result(60), result(62), result(61)]
        q.steps[5].tests = [result(61), result(60), result(62)]
        q.at, q.saved_to = len(q.steps), "demo.json"
        app.render_main()
        grab(root, out / f"{name}-tweaks-quick-done.png")
        app.tweak_queue, app.queue_note = None, None
        app.select(msaa, add=False)
        app.recorder = _Recording()
        app.handle("started", {"foreground": "cs2.exe"})
        grab(root, out / f"{name}-recording.png")
        app.recorder = None
        app.on_close()
        root, app = open_window(name, data, sharing="ask")
        grab(root, out / f"{name}-share-ask.png")
        app.consent_yes()
        for _ in range(100):  # let the (offline) sync finish, then handle its event
            root.after(50)
            root.update()
            while not app.events.empty():
                app.handle(*app.events.get())
            if not app.share_busy:
                break
        grab(root, out / f"{name}-share-on.png")
        app.ask_forget()
        grab(root, out / f"{name}-share-delete.png")
        app.cancel_confirm()
        app.on_close()
        root, app = open_window(name, empty, setup_missing=True)
        grab(root, out / f"{name}-setup.png")
        app.on_close()


def main() -> None:
    if sys.platform == "win32":  # screen coordinates in real pixels for the grab
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("out", type=Path, help="folder for the PNGs")
    p.add_argument(
        "--readme", action="store_true", help="only window-dark.png and window-light.png"
    )
    p.add_argument("--theme", choices=["dark", "light"], help="one theme only")
    p.add_argument(
        "--allow-fallback",
        action="store_true",
        help="shoot even when a type role falls back from IBM Plex (Linux Tk)",
    )
    a = p.parse_args()
    # the window registers its fonts in gui.main(); the shots must too, or every shot renders
    # Segoe UI and Consolas (design audit S4-01)
    theme.load_fonts()
    probe = tk.Tk()
    probe.withdraw()
    faces = theme.font_families(probe)
    probe.destroy()
    for role, (face, ok) in faces.items():
        print(f"  {role:<11} {face}{'' if ok else '   <- fallback'}")
    off = [role for role, (_face, ok) in faces.items() if not ok]
    if off and not a.allow_fallback:
        sys.exit(
            f"{len(off)} type roles fall back from IBM Plex ({', '.join(off)}), so the shots "
            "wouldn't show the design. On Windows check frametrace/assets/fonts; on Linux pass "
            "--allow-fallback for a layout check."
        )
    shots(a.out, [a.theme] if a.theme else ["dark", "light"], a.readme)


if __name__ == "__main__":
    main()
