"""Frametrace window, in the bench-instrument design (design/frametrace-design).

Layout: a top bar with the status lamp and the one yellow button, a left rail with the
capture controls and the list of captures, and a main column for the selected capture
(verdict, scope, readouts, checks) with Report, System and Compare tabs.

All slow work (PresentMon, analysis, system info, downloads, reading traces) runs on
worker threads. Workers never touch widgets: they put (kind, payload) on self.events,
and poll() handles them on the Tk thread every 100 ms.
"""

from __future__ import annotations

import ctypes
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from frametrace import (
    capture,
    download,
    extension,
    feed,
    goals,
    hotkey,
    market,
    presentmon,
    report,
    share,
    summary,
    sysinfo,
    systest,
    testqueue,
    theme,
    tweaks,
)
from frametrace import trace as tracemod
from frametrace.instruments import (
    Check,
    DeltaBar,
    FlatButton,
    KeyCap,
    Lamp,
    PanelHead,
    Readout,
    RichText,
    Scope,
    ScrollFrame,
    Segmented,
    SilkHint,
    SplitBar,
    Switch,
    Tabs,
    ThinScrollbar,
    baseline_gap,
    frame,
    label,
    mid,
    placeholder,
    rule,
    set_silk,
    silk,
    swatch,
    wheel_steps,
    wordmark,
)
from frametrace.theme import px, sp, track

SETTINGS_PATH = Path(os.environ.get("APPDATA", Path.home())) / "Frametrace" / "settings.json"
ASSETS = Path(__file__).parent / "assets"
APP_ID = "melle62.Frametrace"
DEFAULTS = {
    "hotkey": "F10",
    "length_s": 30,
    "manual": False,
    "process_name": "",
    "benchmark": "",  # the tag the next captures get ("Mirage Benchmark"); empty: none
    "sound": True,
    "theme": "dark",
    "goal": goals.DEFAULT_GOAL,
    "target_fps": "",
    "collapsed": [],  # capture groups folded shut in the list
    "capture_open": False,  # the recording settings (hotkey, length, game, beep) unfolded
    "bases": {},  # heading key -> a run of the setup the user pinned as that heading's base
    "chosen": {},  # heading key -> a run of the setup the user keeps as their settings
    "share": None,  # share captures with the dataset: None = not asked yet
    "test_queue": False,  # Melvin's: the tweak test queue (users get presets instead)
    "tweak_pick": [],  # system tweaks ticked for the test queue
    "queue_runs": None,  # runs per step of the test queue (None: 5 for quick, 3 for bench)
    "queue_mode": testqueue.QUICK,  # quick: Frametrace's own system test; bench: benchmark runs
}
LENGTHS = ["10", "20", "30", "60", "90", "100", "120", "180", "300"]
RAIL_MIN, RAIL_MAX = 280, 640  # the rail's width range, 100% pixels
TABS = ["Summary", "Report", "Game", "System", "Compare"]
LAYER_PAGE = "baseline:"  # profile_key for a baseline's page: LAYER_PAGE + its id
EXT_LINES = 200  # an extension run's lines kept for its panel
EXT_SHOWN = 14  # the newest of them the panel shows
EXT_PREVIEW_MS = 200  # an extension's preview is drawn again this long after the last change
LAYER_WIDE = 720  # px of page: a baseline's table goes one line a row (two metrics)
ROW_H = 28  # a one-line row in the captures rail (design-model capture_list.row)
CHEVRON = 10  # the rail's fold chevrons (design-model iconography.sizes.chevron)


def work_area(root: tk.Misc) -> tuple[int, int, int, int]:
    """(x, y, width, height) of the primary screen without the taskbar (Windows), else the
    whole screen."""
    if sys.platform == "win32":
        try:
            rect = (ctypes.c_long * 4)()
            if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rect), 0):
                left, top, right, bottom = rect
                return left, top, right - left, bottom - top  # SPI_GETWORKAREA
        except (AttributeError, OSError):
            pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


class Menu(tk.Menu):
    """A context menu. Windows draws a disabled entry in the menu's foreground until it's
    hovered, so it looked clickable: before the menu opens, each disabled entry (in its
    submenus too) gets the quiet foreground itself."""

    def __init__(self, master, quiet: str, **kw):
        super().__init__(master, **kw)
        self.quiet = quiet

    def dim(self) -> None:
        end = self.index("end")
        for i in range(0 if end is None else end + 1):
            if self.type(i) not in ("command", "cascade", "checkbutton", "radiobutton"):
                continue
            if str(self.entrycget(i, "state")) == "disabled":
                self.entryconfigure(i, foreground=self.quiet)
            if self.type(i) == "cascade" and self.entrycget(i, "menu"):
                sub = self.nametowidget(self.entrycget(i, "menu"))
                if isinstance(sub, Menu):
                    sub.dim()

    def tk_popup(self, x, y, entry="") -> None:
        self.dim()
        super().tk_popup(x, y, entry)


GOAL_LABELS = {g.label: g.key for g in goals.GOALS.values()}
NOTE_MS = 2000  # how long a confirmation stays up
CHANNEL_COLOR = {"fps": "ch1"}  # the FPS pane is CH1's signal as a rate: same swatch


def load_settings() -> dict:
    try:
        return {**DEFAULTS, **json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def save_settings(settings: dict) -> None:
    try:
        SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_PATH.write_text(json.dumps(settings, indent=1), encoding="utf-8")
    except OSError:
        pass


def flow(holder: tk.Frame, cells: list[tk.Widget], gap_x: int, gap_y: int) -> None:
    """Grid cells left to right in as many equal columns as fit the holder's width, and again
    whenever that width changes (an extension's checkboxes, say)."""
    if not cells:
        return
    shown = {"cols": 0, "cell": 0}

    def place(width: int) -> None:
        # the cells' size is known once Tk has laid them out: the first <Configure> places
        # them again with it
        cell = max(c.winfo_reqwidth() for c in cells) + gap_x
        cols = max(1, min(len(cells), (width + gap_x) // cell if width > 1 else 3))
        if (cols, cell) == (shown["cols"], shown["cell"]):
            return
        for i in range(max(cols, shown["cols"])):
            holder.columnconfigure(i, minsize=cell if i < cols else 0)
        shown.update(cols=cols, cell=cell)
        for i, c in enumerate(cells):
            c.grid(row=i // cols, column=i % cols, sticky="w", pady=(0, gap_y))

    place(holder.master.winfo_width())
    holder.bind("<Configure>", lambda e: place(e.width), add="+")


def exe_of(s: feed.Setup) -> str:
    """The exe a row's runs come from (lower case)."""
    return feed.exe(s.runs[0][1])


def _clock(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 60:02d}:{s % 60:02d}"


class App:
    def __init__(
        self, root: tk.Tk, captures_root: Path | None = None, extensions_root: Path | None = None
    ):
        self.root = root
        self.captures_root = captures_root
        self.extensions_root = extensions_root  # None: extension.ROOT
        self.events: queue.Queue = queue.Queue()
        self.settings = load_settings()
        self.system: sysinfo.SystemInfo | None = None
        self.recorder: capture.Recorder | None = None
        self.listener: hotkey.HotkeyListener | None = None
        self.captures: list[tuple[Path, dict]] = []
        self.selected: list[Path] = []
        self.traces: dict[Path, tracemod.Trace | None] = {}
        self.loading: set[Path] = set()
        self.setup_issue: tuple[str, str, list] | None = None  # (level, text, buttons)
        self.capture_error: str | None = None
        self.confirm: tuple[str, list] | None = None  # (text, buttons): a question in the banner
        self.rail_order: list[Path] = []  # setups as the list shows them, for the arrow keys
        self.feed: list[feed.Heading] = []  # the list: headings of setups (frametrace.feed)
        self.renamed: dict[str, str] = {}  # baselines renamed by the last _repoint()
        self.setups: dict[Path, feed.Setup] = {}  # every run's folder -> its setup
        self.profile_key: str | None = None  # a heading whose game profile is shown
        self.drag: dict | None = None  # a row being dragged in the list
        self.drop_targets: dict = {}  # list widgets a dragged row can land on
        self.record_info: dict = {}
        self.note_job: str | None = None
        self.poll_job: str | None = None
        self.closed = False
        self.ext_run: dict | None = None  # an extension run from a game's page (start_extension)
        self.close_after_ext = False  # the window closes once the run has stopped
        self.ext_preview: dict | None = None  # the shown preview's extension and lines box
        self.ext_preview_job: str | None = None
        self.captures_sig: tuple = ()  # capture.captures_signature at the last refresh
        self.captures_checked = 0.0  # time.monotonic() of the last look at the folder
        self.pm_status = ("idle", "PresentMon", "checking")
        self.trace_status = ("idle", "Trace access", "checking")
        self.sharer = share.Sharer()
        self.share_busy = False  # a sync runs on a worker thread
        self.share_again = False  # something changed while it ran
        self.share_status = self._share_status()
        self.view_tweaks = False  # the System tweaks page is shown
        self.view_market = False  # the Market page is shown
        self.market_items: list | None = None  # market.Listing: the index, read on a worker
        self.market_error: str | None = None
        self.market_busy: str | None = None  # what the worker is doing, in words
        self.market_custom: market.Custom | None = None  # downloaded, waiting for a yes
        self.tweak_states: dict[str, str] | None = None  # tweak id -> state, read on a worker
        self.tweak_reading = False
        self.tweak_machine: tweaks.Machine | None = None  # this PC, for the gates (tweaks.GATES)
        self.x3d_status: list[tuple[bool | None, str]] | None = None  # tweaks.x3d_check
        self.tweak_busy: str | None = None  # what the worker is switching, in words
        self.tweak_error: str | None = None
        self.test_pick: set[str] = set(self.settings.get("tweak_pick") or [])
        self.tweak_queue = testqueue.Queue.load()  # a test queue survives a restart
        self.queue_paused = False  # a switch failed: the queue waits for Retry
        self.queue_note: str | None = None  # why the last run didn't count
        self.queue_widgets: dict = {}
        if self.tweak_queue is not None:
            self.view_tweaks = True  # back after a restart of Windows: carry on

        theme.set_scale(root)
        root.title("Frametrace")
        w, h = px(1200), px(820)
        # inside the work area (the screen without the taskbar): at 150% the window's frame
        # reached the screen's bottom edge, behind the taskbar (design audit S4-09)
        ax, ay, aw, ah = work_area(root)
        w = min(w, int(aw * 0.92))
        h = min(h, int(ah * 0.92) - px(40))  # the title bar and frame sit outside h
        x, y = ax + (aw - w) // 2, ay + max(0, (ah - h - px(40)) // 2)
        root.geometry(f"{w}x{h}+{x}+{y}")
        root.minsize(min(px(1000), w), min(px(680), h))
        self._set_icon()
        # the native frame exists only once the window is mapped (and again after restore)
        root.bind(
            "<Map>",
            lambda e: e.widget is root and theme.set_title_bar(root, self.t.dark, self.t.c),
            add="+",
        )
        self.fonts = theme.make_fonts(root)
        # state shared by both themes: the variables survive a rebuild
        self.hotkey_var = tk.StringVar(value=self.settings["hotkey"])
        self.manual_var = tk.BooleanVar(value=self.settings["manual"])
        self.length_var = tk.StringVar(value=str(self.settings["length_s"]))
        self.process_var = tk.StringVar(value=self.settings["process_name"])
        self.benchmark_var = tk.StringVar(value=self.settings.get("benchmark") or "")
        self.sound_var = tk.BooleanVar(value=self.settings["sound"])
        self.theme_var = tk.StringVar(value=self.settings.get("theme", "dark"))
        self.goal_var = tk.StringVar(value=goals.get(self.settings.get("goal")).label)
        self.target_var = tk.StringVar(value=str(self.settings.get("target_fps") or ""))
        self.share_var = tk.BooleanVar(value=self.sharing())
        mode = self.settings.get("queue_mode")
        self.queue_mode_var = tk.StringVar(
            value=mode if mode in (testqueue.QUICK, testqueue.BENCH) else testqueue.QUICK
        )
        runs = self.settings.get("queue_runs")
        if runs not in testqueue.RUN_CHOICES:
            quick = self.queue_mode_var.get() == testqueue.QUICK
            runs = testqueue.QUICK_RUNS if quick else testqueue.DEFAULT_RUNS
        self.queue_runs_var = tk.IntVar(value=runs)
        self.hotkey_note = ("", "text3")
        self.market_url_var = tk.StringVar()

        self.build()
        self.manual_var.trace_add("write", lambda *_: self._paint_length())
        self._bind_keys()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        threading.Thread(target=self._load_system, daemon=True).start()
        self.check_setup()
        self.refresh_history(select_first=True)
        self.kick_share()
        if self.view_tweaks:
            self.read_tweaks()
        self.poll_job = root.after(100, self.poll)

    def _set_icon(self) -> None:
        try:
            images = [tk.PhotoImage(file=str(ASSETS / f"icon-{s}.png")) for s in (256, 48, 32, 16)]
            self.root.iconphoto(True, *images)
            self._icons = images  # Tk keeps only a reference
        except (tk.TclError, OSError):
            pass

    def _bind_keys(self) -> None:
        r = self.root
        r.bind_all("<Control-c>", self._key_copy, add="+")
        r.bind_all("<Control-o>", lambda _e: self.open_selected(), add="+")
        r.bind_all("<Control-Tab>", lambda _e: (self.tabs.cycle(1), "break")[1], add="+")
        for seq in ("<Control-Shift-Tab>", "<Control-ISO_Left_Tab>"):
            try:
                r.bind_all(seq, lambda _e: (self.tabs.cycle(-1), "break")[1], add="+")
            except tk.TclError:  # ISO_Left_Tab is an X11 keysym
                pass
        r.bind_all("<Up>", lambda e: self._key_move(e, -1), add="+")
        r.bind_all("<Down>", lambda e: self._key_move(e, 1), add="+")
        r.bind_all("<F2>", lambda e: self._key_selected(e, self.rename_capture), add="+")
        r.bind_all("<Delete>", lambda e: self._key_all(e, self.ask_delete), add="+")
        for seq in ("<Control-g>", "<Control-G>"):
            r.bind_all(seq, lambda e: self._key_all(e, self.ask_group), add="+")
        r.bind_all("<Escape>", self._key_escape, add="+")

    @staticmethod
    def _typing(widget) -> bool:
        return isinstance(widget, (tk.Entry, ttk.Entry, ttk.Combobox, tk.Text)) and not isinstance(
            widget, RichText
        )

    def _key_copy(self, e) -> str | None:
        w = e.widget
        if self._typing(w):
            try:  # let a text field copy its own selection
                if (
                    w.selection_present()
                    if hasattr(w, "selection_present")
                    else w.tag_ranges("sel")
                ):
                    return None
            except tk.TclError:
                pass
        self.copy_shown()
        return "break"

    def _key_selected(self, e, action) -> str | None:
        """F2 / Delete on the selected capture, unless a text field has the keys."""
        if self._typing(e.widget) or not self.selected:
            return None
        action(self.selected[-1])
        return "break"

    def _key_all(self, e, action) -> str | None:
        """Delete / Ctrl+G on every selected row's runs, unless a text field has the keys."""
        if self._typing(e.widget) or not self._in_main(e) or not self.selected or self.on_page:
            return None
        action(self.selected_folders())
        return "break"

    def _key_escape(self, e) -> str | None:
        """Esc drops a multiple selection back to the row clicked last."""
        if self._typing(e.widget) or not self._in_main(e) or len(self.selected) < 2 or self.confirm:
            return None
        self.select(self.selected[-1], add=False)
        return "break"

    def _in_main(self, e) -> bool:
        """The key went to the main window, not a dialog over it."""
        try:
            return e.widget.winfo_toplevel() is self.root
        except (AttributeError, KeyError, tk.TclError):
            return False

    def selected_rows(self) -> list[feed.Setup]:
        return [self.setups[k] for k in self.selected if k in self.setups]

    def selected_folders(self) -> list[Path]:
        """Every run of the selected rows, once (a bundle and one of its runs can both be
        selected)."""
        out: list[Path] = []
        for r in self.selected_rows():
            out += [f for f in r.folders if f not in out]
        return out

    def _runs_of(self, folder: Path) -> list[Path]:
        s = self.setup_for(folder)
        return s.folders if s else [folder]

    def _key_move(self, e, step: int) -> str | None:
        if self._typing(e.widget) or not self.captures:
            return None
        folders = self.rail_order or [f for f, _ in self.captures]
        cur = self.selected[-1] if self.selected else None
        i = folders.index(cur) + step if cur in folders else 0
        if 0 <= i < len(folders):
            self.select(folders[i], add=False)
        return "break"

    # --- building -----------------------------------------------------------------------------

    def build(self) -> None:
        for child in self.root.winfo_children():
            child.destroy()
        self.t = t = theme.apply(self.root, self.settings.get("theme", "dark"), self.fonts)
        theme.set_title_bar(self.root, t.dark, t.c)  # a rebuild: the window is already shown

        self._build_topbar()
        self.progress = tk.Canvas(
            self.root, height=px(2), bg=t.c["background"], highlightthickness=0, bd=0
        )
        self.progress.pack(fill="x")
        rule(self.root, t).pack(fill="x")
        body = frame(self.root, t)
        body.pack(fill="both", expand=True)
        self._build_rail(body)
        self._build_sash(body)
        self._build_main(body)
        self.render_rail()
        self.render_setup()
        self.render_main()
        self.set_status()

    def _build_topbar(self) -> None:
        t = self.t
        bar = frame(self.root, t, height=px(theme.CONTROL["top_bar"]))
        bar.pack(fill="x")
        bar.pack_propagate(False)
        wordmark(bar, t).pack(side="left", padx=(sp("md"), 0))
        rule(bar, t, vertical=True).pack(side="left", fill="y", padx=sp("lg"), pady=sp("md"))
        self.status_lamp = Lamp(bar, t, "idle")
        self.status_lamp.pack(side="left")
        self.status_word = silk(bar, t, "Ready", fg="text1")
        self.status_word.pack(side="left", padx=(sp("sm"), sp("sm_plus")))
        self.status_hint = frame(bar, t)
        self.status_hint.pack(side="left")

        self.start_btn = FlatButton(
            bar, t, "Start capture", self.toggle_capture, "primary", key=self.hotkey_var.get()
        )
        self.start_btn.pack(side="right", padx=(sp("md"), sp("md")))
        self.theme_var.set(t.name)
        Segmented(
            bar, t, [("Dark", "dark"), ("Light", "light")], self.theme_var, self.toggle_theme
        ).pack(side="right")
        self.tweaks_btn = FlatButton(bar, t, "System tweaks", self.open_tweaks, "ghost")
        self.tweaks_btn.pack(side="right", padx=(0, sp("md")))
        self.market_btn = FlatButton(bar, t, "Market", self.open_market, "ghost")
        self.market_btn.pack(side="right", padx=(0, sp("xs")))

    def default_rail_width(self) -> int:
        """A fifth of the screen (in 100% pixels), within 320 to 440: long run names get room
        on a big monitor without crowding a laptop."""
        screen = self.root.winfo_screenwidth() / theme.SCALE
        return int(max(320, min(440, screen * 0.2)))

    def _build_rail(self, body: tk.Frame) -> None:
        t = self.t
        logical = int(self.settings.get("rail_width") or self.default_rail_width())
        self.rail_w = px(max(RAIL_MIN, min(RAIL_MAX, logical)))
        rail = frame(body, t, width=self.rail_w)
        rail.pack(side="left", fill="y")
        rail.pack_propagate(False)
        self.rail = rail

        # recording settings are set once: they fold away under their own section title, with a
        # one-line summary. (The goal isn't here: it only shapes the text for the AI, so it sits
        # by the Copy button.)
        sec = frame(rail, t)
        sec.pack(fill="x", padx=sp("md"), pady=(sp("md"), sp("sm_plus")))
        key_w = sp("sm_plus") + max(
            t.fonts["body_sm"].measure(w) for w in ("Hotkey", "Length", "Game", "Benchmark")
        )
        fold = tk.Frame(sec, bg=t.c["background"], cursor="hand2")
        fold.pack(fill="x")
        self.fold_chev = frame(fold, t, width=px(CHEVRON), height=px(CHEVRON))
        self.fold_chev.pack(side="left", padx=(0, sp("sm")))
        fold_name = silk(fold, t, "Recording")
        fold_name.pack(side="left")
        self.fold_sum = label(fold, t, "", font="mono_xs", fg="text3", anchor="e")
        self.fold_sum.pack(side="right")
        for w in (fold, self.fold_chev, fold_name, self.fold_sum):
            w.bind("<Button-1>", lambda _e: self.toggle_capture_settings())
        # the benchmark is the one recording setting that changes with the scene: it stays open
        # under RECORDING's title while the rest folds. Type one, or pick a tag a capture has
        bench = frame(sec, t)
        bench.pack(fill="x", pady=(sp("sm"), 0))
        bench.columnconfigure(0, minsize=key_w)
        bench.columnconfigure(1, weight=1)
        label(bench, t, "Benchmark", fg="text2").grid(row=0, column=0, sticky="w")
        self.benchmark_box = ttk.Combobox(
            bench,
            textvariable=self.benchmark_var,
            values=self.benchmark_tags(),
            postcommand=self._fill_benchmarks,
            font=t.fonts["body_sm"],
        )
        self.benchmark_box.grid(row=0, column=1, sticky="ew")
        self.benchmark_box.bind("<<ComboboxSelected>>", lambda _e: self.apply_benchmark())
        self.benchmark_box.bind("<Return>", lambda _e: self.apply_benchmark())
        self.benchmark_box.bind("<FocusOut>", lambda _e: self.apply_benchmark(), add="+")
        placeholder(
            self.benchmark_box, t, self.benchmark_var, "e.g. Mirage Benchmark", font="body_sm"
        )
        self.capture_more = frame(sec, t)
        grid = frame(self.capture_more, t)
        grid.pack(fill="x", pady=(sp("xs"), 0))
        grid.columnconfigure(0, minsize=key_w)
        grid.columnconfigure(1, weight=1)

        label(grid, t, "Hotkey", fg="text2").grid(row=0, column=0, sticky="w", pady=sp("xs"))
        combo = ttk.Combobox(
            grid,
            textvariable=self.hotkey_var,
            values=hotkey.SUGGESTED,
            width=12,
            font=t.fonts["mono_sm"],
        )
        combo.grid(row=0, column=1, sticky="ew", pady=sp("xs"))
        theme.list_font(combo, t.fonts["mono_sm"])  # keys are mono; the other lists are words
        self.hotkey_box = combo
        combo.bind("<<ComboboxSelected>>", lambda _e: self.apply_hotkey())
        combo.bind("<Return>", lambda _e: self.apply_hotkey())
        combo.bind("<FocusOut>", lambda _e: self.apply_hotkey())
        self.hotkey_note_box = frame(grid, t)
        self.hotkey_note_box.grid(row=1, column=1, sticky="ew", pady=(0, sp("xs")))
        Lamp(self.hotkey_note_box, t, "error").pack(
            side="left", anchor="n", pady=(mid(t, "caption", px(8)), 0), padx=(0, sp("sm"))
        )
        self.hotkey_label = RichText(
            self.hotkey_note_box, t, "", font="caption", mono="mono_xs", fg="text1",
            bg="background",
        )  # fmt: skip
        self.hotkey_label.pack(side="left", fill="x", expand=True)
        self._show_hotkey_note()

        label(grid, t, "Length", fg="text2").grid(row=2, column=0, sticky="w", pady=sp("xs"))
        ln = frame(grid, t)
        ln.grid(row=2, column=1, sticky="ew", pady=sp("xs"))
        Segmented(ln, t, [("Fixed", False), ("Manual", True)], self.manual_var, self.save).pack(
            side="left"
        )
        self.length_box = ttk.Combobox(
            ln, textvariable=self.length_var, values=LENGTHS, width=4, font=t.fonts["mono_sm"]
        )
        self.length_box.pack(side="left", padx=(sp("sm"), sp("xs")), fill="x", expand=True)
        theme.list_font(self.length_box, t.fonts["mono_sm"])
        self.length_box.bind("<<ComboboxSelected>>", lambda _e: self.save())
        self.length_box.bind("<Return>", lambda _e: self.save())
        self.length_box.bind("<FocusOut>", lambda _e: self.save())
        label(ln, t, "s", font="mono_sm", fg="text3").pack(side="left")
        self._paint_length()

        label(grid, t, "Game", fg="text2").grid(row=3, column=0, sticky="w", pady=sp("xs"))
        entry = ttk.Entry(
            grid, textvariable=self.process_var, style="Mono.TEntry", font=t.fonts["mono_sm"]
        )
        entry.grid(row=3, column=1, sticky="ew", pady=sp("xs"))
        entry.bind("<FocusOut>", lambda _e: self.save(), add="+")
        entry.bind("<Return>", lambda _e: self.save(), add="+")
        placeholder(entry, t, self.process_var, "empty = auto-detect")
        Check(self.capture_more, t, "Beep on start and stop", self.sound_var, self.save).pack(
            anchor="w", pady=(sp("sm"), 0)
        )
        if self.sharer.available:
            Check(
                self.capture_more, t, "Share captures with the dataset", self.share_var,
                self.apply_share,
            ).pack(anchor="w", pady=(sp("sm"), 0))  # fmt: skip
        self._paint_capture_more()

        rule(rail, t).pack(fill="x")
        foot = frame(rail, t)
        foot.pack(side="bottom", fill="x", padx=sp("md"), pady=sp("sm_plus"))
        self.foot = foot
        rule(rail, t).pack(side="bottom", fill="x")

        # the list's header: CAPTURES and its count, then the column heads over the rows'
        # value and change columns (right edges matched to the rows below)
        head = frame(rail, t)
        head.pack(fill="x", padx=(sp("md"), sp("md")), pady=(sp("md"), sp("xs")))
        silk(head, t, "Captures").pack(side="left")
        self.count_label = label(head, t, "", font="mono_xs", fg="text3")
        self.count_label.pack(side="left", padx=(sp("sm"), 0))
        _, delta_w = self._rail_widths()
        self.col_delta_name = silk(head, t, "vs base", fg="text3")
        # as wide as the rows' change column, or the head if that's wider; the value head
        # then still ends where the rows' value column ends
        wide = max(delta_w, self.col_delta_name.winfo_reqwidth())
        self.col_pad = (max(0, sp("sm") - (wide - delta_w)), sp("sm"))
        self.col_delta_name.destroy()
        tall = t.fonts["label"].metrics("linespace")
        self.col_delta = frame(head, t, width=wide, height=tall)
        self.col_delta.pack(side="right", padx=self.col_pad)
        self.col_delta.pack_propagate(False)
        self.col_delta_name = silk(self.col_delta, t, "vs base", fg="text3")
        self.col_delta_name.pack(side="right")
        self.col_value = silk(head, t, "", fg="text3")
        self.col_value.pack(side="right")
        self.drag_hint = label(head, t, "", font="mono_xs", fg="text1", anchor="e")
        self.list = ScrollFrame(rail, t)
        self.list.pack(fill="both", expand=True, padx=(sp("sm"), sp("2xs")))

    def _build_sash(self, body: tk.Frame) -> None:
        """The rail's right edge: a 1px rule in a 7px grip. Drag it to widen the list (long run
        names need it), double-click for the default width. The width is remembered."""
        t = self.t
        sash = tk.Frame(body, bg=t.c["background"], width=px(8), cursor="sb_h_double_arrow")
        sash.pack(side="left", fill="y")
        line = tk.Frame(sash, bg=t.c["border"], width=1, cursor="sb_h_double_arrow")
        line.place(relx=0.5, y=0, relheight=1)
        for w in (sash, line):
            w.bind("<ButtonPress-1>", self._sash_press)
            w.bind("<B1-Motion>", self._sash_move)
            w.bind("<ButtonRelease-1>", self._sash_release)
            w.bind("<Double-1>", lambda _e: self.set_rail_width(None))
        self.sash = sash

    def _sash_press(self, e) -> None:
        self._sash_from = (e.x_root, self.rail_w)

    def _sash_move(self, e) -> None:
        start = getattr(self, "_sash_from", None)
        if not start:
            return
        most = min(px(RAIL_MAX), max(px(RAIL_MIN), self.root.winfo_width() // 2))
        self.rail_w = max(px(RAIL_MIN), min(most, start[1] + e.x_root - start[0]))
        self.rail.configure(width=self.rail_w)

    def _sash_release(self, _e) -> None:
        if getattr(self, "_sash_from", None):
            self._sash_from = None
            self.set_rail_width(round(self.rail_w / theme.SCALE))

    def set_rail_width(self, logical: int | None) -> None:
        """Remember the rail's width (100% pixels; None: the default) and redraw the list."""
        if logical is None:
            self.settings.pop("rail_width", None)
            logical = self.default_rail_width()
        else:
            self.settings["rail_width"] = int(max(RAIL_MIN, min(RAIL_MAX, logical)))
        save_settings(self.settings)
        self.rail_w = px(max(RAIL_MIN, min(RAIL_MAX, logical)))
        self.rail.configure(width=self.rail_w)
        self.render_rail()

    def benchmark_tags(self) -> list[str]:
        """Benchmark tags to pick from: the one being typed, then every tag a capture has,
        the newest used first."""
        tags = feed.benchmarks(getattr(self, "captures", []) or [])
        mine = (self.settings.get("benchmark") or "").strip()
        if mine and mine.casefold() not in {g.casefold() for g in tags}:
            tags.insert(0, mine)
        return tags

    def _fill_benchmarks(self) -> None:
        try:
            self.benchmark_box.configure(values=self.benchmark_tags())
        except (tk.TclError, AttributeError):
            pass

    def apply_benchmark(self) -> None:
        """The typed or picked tag goes on the next captures. A tag that matches an existing
        one apart from case takes that one's spelling, so "mirage benchmark" stays one tag."""
        text = " ".join(self.benchmark_var.get().split())[:80]
        same = next((g for g in self.benchmark_tags() if g.casefold() == text.casefold()), None)
        if same and same != text:
            text = same
        if text != self.benchmark_var.get():
            self.benchmark_var.set(text)
        if text != (self.settings.get("benchmark") or ""):
            self.settings["benchmark"] = text
            save_settings(self.settings)
            self.set_status()
        self._fill_benchmarks()

    def _capture_summary(self) -> str:
        """The folded recording settings in one mono line: F10 · 30 s · auto."""
        length = "manual" if self.manual_var.get() else f"{self.length_seconds()} s"
        game = self.process_var.get().strip() or "auto"
        return f"{self.hotkey_var.get() or '?'} · {length} · {self._fit(game, 'mono_xs', px(70))}"

    def _paint_capture_more(self) -> None:
        """Open the recording settings when asked, or when the hotkey needs attention."""
        try:
            opened = bool(self.settings.get("capture_open")) or bool(self.hotkey_note[0])
            for child in self.fold_chev.winfo_children():
                child.destroy()
            self._chevron(self.fold_chev, not opened, "background").pack()
            if opened:
                self.capture_more.pack(fill="x")
                self.fold_sum.configure(text="")
            else:
                self.capture_more.pack_forget()
                self.fold_sum.configure(text=self._capture_summary())
        except (tk.TclError, AttributeError):
            pass

    def toggle_capture_settings(self) -> None:
        self.settings["capture_open"] = not self.settings.get("capture_open")
        save_settings(self.settings)
        self._paint_capture_more()

    def _paint_target(self) -> None:
        """The target FPS field shows only for "Hit a target FPS" (empty: the refresh rate)."""
        try:
            if self.goal_key() == "target":
                self.target_row.pack(side="left", after=self.goal_box)
            else:
                self.target_row.pack_forget()
        except (tk.TclError, IndexError, AttributeError):
            pass

    def goal_key(self) -> str:
        return GOAL_LABELS.get(self.goal_var.get(), goals.DEFAULT_GOAL)

    def target_fps(self) -> int | None:
        """The typed target, or None (the report then uses the display's refresh rate)."""
        try:
            v = int(float(self.target_var.get()))
        except ValueError:
            return None
        return v if 10 <= v <= 1000 else None

    def apply_goal(self) -> None:
        """A new goal re-renders the list, the shown capture, comparison or profile."""
        self._paint_target()
        self.save()
        self.render_rail()
        if self.current_result() or len(self.selected) == 2 or self.on_page:
            self.render_main()

    def _paint_length(self) -> None:
        try:
            self.length_box.configure(state="disabled" if self.manual_var.get() else "normal")
        except tk.TclError:
            pass

    def _build_main(self, body: tk.Frame) -> None:
        t = self.t
        main = frame(body, t)
        main.pack(side="left", fill="both", expand=True)
        self.main = main
        gutter = (sp("lg"), sp("lg"))

        self.banner = frame(main, t)
        self.header = frame(main, t)
        self.header.pack(fill="x", padx=gutter, pady=(sp("md"), sp("sm")))
        self.header.bind("<Configure>", lambda _e: self._fit_header(), add="+")
        self.tabs = Tabs(main, t, TABS, self.show_tab)
        self.tabs.pack(fill="x", padx=gutter)
        self.tab_hint = SilkHint(self.tabs.extra, t)
        self.tab_hint.pack(side="right")
        self.tabs.bind("<Configure>", lambda _e: self._fit_hint(), add="+")

        actions = frame(main, t)
        actions.pack(side="bottom", fill="x", padx=gutter, pady=(sp("sm"), sp("md")))
        # the goal only shapes what the AI is asked (the report, the comparison, the profile),
        # so it's picked right where that text is copied
        silk(actions, t, "Goal").pack(side="left", padx=(0, sp("sm")))
        goal_box = ttk.Combobox(
            actions,
            textvariable=self.goal_var,
            values=list(GOAL_LABELS),
            state="readonly",
            font=t.fonts["body_sm"],
            width=max(len(g) for g in GOAL_LABELS),
        )
        goal_box.pack(side="left")
        goal_box.bind("<<ComboboxSelected>>", lambda _e: self.apply_goal())
        self.goal_box = goal_box
        self.target_row = frame(actions, t)
        tentry = ttk.Entry(
            self.target_row,
            textvariable=self.target_var,
            style="Mono.TEntry",
            font=t.fonts["mono_sm"],
            width=6,
        )
        tentry.pack(side="left", padx=(sp("sm"), sp("xs")))
        tentry.bind("<FocusOut>", lambda _e: self.apply_goal(), add="+")
        tentry.bind("<Return>", lambda _e: self.apply_goal(), add="+")
        placeholder(tentry, t, self.target_var, "Hz")
        label(self.target_row, t, "FPS", font="mono_sm", fg="text3").pack(side="left")
        self.target_widgets = (self.target_row,)
        self.goal_rule = rule(actions, t, vertical=True)
        self.goal_rule.pack(side="left", fill="y", padx=sp("md"), pady=sp("xs"))
        self._paint_target()
        self.copy_btn = FlatButton(actions, t, "Copy report", self.copy_shown, "secondary")
        self.copy_btn.pack(side="left")
        self.folder_btn = FlatButton(actions, t, "Open folder", self.open_selected, "ghost")
        self.folder_btn.pack(side="left", padx=(sp("sm"), 0))
        self.compare_btn = FlatButton(
            actions, t, "Compare", lambda: self.tabs.select("Compare"), "ghost"
        )
        self.compare_btn.pack(side="left", padx=(sp("xs"), 0))
        self.note = frame(actions, t)
        self.note.pack(side="right")

        # the thin scrollbar sits in the right gutter, so content keeps a 24 px edge
        self.pages = frame(main, t)
        self.pages.pack(
            fill="both",
            expand=True,
            padx=(sp("lg"), sp("lg") - sp("sm") - px(6)),
            pady=(sp("sm_plus"), 0),
        )
        self.page_summary = ScrollFrame(self.pages, t)
        self._build_summary(self.page_summary.inner)
        self.page_text = frame(self.pages, t)
        well = frame(self.page_text, t, border="border")
        sb = ThinScrollbar(self.page_text, t, lambda *a: self.text.yview(*a))
        # about 110 characters a line at most: on a wide screen a full-width line can't be read
        well.pack_propagate(False)
        well.pack(side="left", fill="y")
        sb.pack(side="left", fill="y", padx=(sp("sm"), 0))
        self.page_text.bind(
            "<Configure>",
            lambda e: well.configure(width=max(px(200), min(e.width - px(16), px(920)))),
        )
        self.text = tk.Text(
            well, wrap="word", font=t.fonts["mono_sm"], bg=t.c["background"], fg=t.c["text1"],
            insertbackground=t.c["text1"], selectbackground=t.c["surface2"],  # not yellow
            selectforeground=t.c["text1"], inactiveselectbackground=t.c["surface2"],
            relief="flat", bd=0, padx=sp("md"), pady=sp("md"), highlightthickness=0,
            spacing1=px(2), spacing2=px(2), spacing3=px(2), cursor="arrow",
        )  # fmt: skip
        self.text.configure(yscrollcommand=sb.set)
        self.text.pack(fill="both", expand=True)
        self.text.bind(
            "<MouseWheel>",
            lambda e: (self.text.yview_scroll(wheel_steps(e) * 3, "units"), "break")[1],
        )
        self.text.tag_configure("head", foreground=t.c["text1"], font=t.fonts["mono_head"])
        self.text.tag_configure("title", foreground=t.c["text1"], font=t.fonts["mono_head"])
        self.text.tag_configure("warn", foreground=t.c["warning"], font=t.fonts["mono_head"])
        self.text.tag_configure("ok", foreground=t.c["success"], font=t.fonts["mono_head"])
        self.text.tag_configure("dim", foreground=t.c["text3"])
        self.page_system = ScrollFrame(self.pages, t)
        self.page_game = ScrollFrame(self.pages, t)
        self.page_compare = ScrollFrame(self.pages, t)
        self.page_profile = ScrollFrame(self.pages, t)
        self.page_profile.bind("<Configure>", self._relayout_layer, add="+")
        self.page_tweaks = ScrollFrame(self.pages, t)
        self.page_market = ScrollFrame(self.pages, t)
        self.compare_scope: Scope | None = None
        self.shown = "Summary"
        self.shown_text = ""

    def _build_summary(self, page: tk.Frame) -> None:
        """The Summary reads top to bottom like a bench note: what limits the frame rate (and
        where the frames went, with each part's time), the numbers in two groups, the trace
        with the hitches it marks, a bundle's runs, then the checks."""
        t = self.t
        gap = (0, px(16))  # between sections; tiles inside a section sit 8 apart

        # verdict: headline, one sentence, then the split bar as its evidence
        v = frame(page, t, "surface1", border="border")
        v.pack(fill="x", pady=gap)
        self.verdict_head = frame(v, t, "surface1")
        self.verdict_head.pack(fill="x", padx=sp("md"), pady=(sp("md"), sp("xs")))
        self.verdict_text = RichText(v, t, "", font="body_sm", mono="mono_sm")
        self.verdict_text.pack(fill="x", padx=sp("md"), pady=(0, sp("md")))
        self.split_box = frame(v, t, "surface1")
        self.split = SplitBar(self.split_box, t)
        self.split.pack(fill="x")
        self.split_legend = frame(self.split_box, t, "surface1")
        self.split_legend.pack(fill="x", pady=(sp("sm"), 0))
        self.split_box.pack(fill="x", padx=sp("md"), pady=(0, sp("md")))

        # readouts: frame rate, then latency, each under a silk-screen legend
        ro = frame(page, t)
        ro.pack(fill="x", pady=gap)
        self.readout_row = ro
        self.readout_legends: list[tk.Widget] = []
        self.readouts: list[Readout] = []
        for i in range(5):
            ro.columnconfigure(i, weight=1, uniform="ro")
            r = Readout(
                ro,
                t,
                ["Average", "1% low", "CPU-side 1% low", "PC latency", "P95 latency"][i],
                "ch1" if i == 0 else None,
            )
            self.readouts.append(r)
        self._group_readouts(["FPS", "FPS", "FPS", "ms", "ms"])

        # a bundle's runs (packed for bundles, under the numbers they explain)
        self.runs_panel = frame(page, t, "surface1", border="border")

        # scope, and under it what it marks: hitches and frames never shown
        s = frame(page, t, "surface1", border="border")
        s.pack(fill="x", pady=gap)
        self.scope_panel = s
        sh = PanelHead(s, t)
        sh.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("sm")))
        self.scope_head = sh
        # the chips keep their room: the scale steps aside first, then the title's suffix
        self.channel_chips: dict[str, tuple] = {}
        for key, name in (
            ("ch3", "CH3 CPU"), ("ch2", "CH2 GPU"), ("ch1", "CH1 FRAME"), ("fps", "FPS"),
        ):  # fmt: skip
            self._channel_toggle(sh.chips, key, name).pack(side="right", padx=(sp("sm"), 0))
        self.scope_suffix = ""
        self.scope_title, self.scope_scale = sh.title, sh.scale
        sh.set_title("FPS and frame time")
        self.scope = Scope(s, t, height=184)
        self.scope.pack(fill="x", padx=sp("md"))
        self.scope_notes = frame(s, t, "surface1")
        self.scope_notes.pack(fill="x", padx=sp("md"), pady=(sp("sm"), sp("sm_plus")))

        # checks, full width: what to look at first, then what's fine
        self.checks_panel = frame(page, t, "surface1", border="border")
        self.checks_panel.pack(fill="x", pady=gap)
        self.low_row = self.checks_panel

    def _group_readouts(self, units: list[str]) -> None:
        """Lay the tiles out in their groups: frame rate (FPS) first, then latency (ms), each
        with a silk legend and a rule above it, and a wider gap between the groups."""
        t = self.t
        for w in self.readout_legends:
            w.destroy()
        self.readout_legends = []
        groups: list[tuple[str, int, int]] = []  # (name, first column, span)
        for i, unit in enumerate(units):
            name = "Frame rate" if unit == "FPS" else "Latency"
            if groups and groups[-1][0] == name:
                groups[-1] = (name, groups[-1][1], groups[-1][2] + 1)
            else:
                groups.append((name, i, 1))
        starts = {first for _, first, _ in groups}
        for i, r in enumerate(self.readouts):
            left = 0 if i == 0 else px(16) if i in starts else px(8)
            r.grid(row=1, column=i, sticky="nsew", padx=(left, 0))
        for name, first, span in groups:
            legend = frame(self.readout_row, t)
            legend.grid(row=0, column=first, columnspan=span, sticky="ew",
                        padx=(0 if first == 0 else sp("md"), 0), pady=(0, sp("sm")))  # fmt: skip
            silk(legend, t, name).pack(side="left")
            rule(legend, t, "border_visible").pack(side="left", fill="x", expand=True,
                                                   padx=(sp("sm"), 0))  # fmt: skip
            self.readout_legends.append(legend)

    def _fill_scope_notes(self, result: dict | None) -> None:
        t = self.t
        for child in self.scope_notes.winfo_children():
            child.destroy()
        items = summary.trace_notes(result) if result else [("Hitches", "---", "")]
        for i, (name, value, more) in enumerate(items):
            box = frame(self.scope_notes, t, "surface1")
            box.pack(side="left", padx=(0 if i == 0 else sp("lg"), 0))
            silk(box, t, name, bg="surface1").pack(side="left", padx=(0, sp("sm")))
            label(box, t, value, font="mono_sm", fg="text1" if result else "text3",
                  bg="surface1").pack(side="left")  # fmt: skip
            if more:
                label(box, t, more, font="mono_xs", fg="text3", bg="surface1").pack(
                    side="left", padx=(sp("sm"), 0)
                )

    def _set_scope_title(self, suffix: str | None = None) -> None:
        """The scope's title names what it shows: FPS only while the FPS pane is on."""
        if suffix is not None:
            self.scope_suffix = suffix
        name = "FPS and frame time" if self.scope.split else "Frame time"
        full = f"{name} · {self.scope_suffix}" if self.scope_suffix else name
        self.scope_head.set_title(full, name)

    def _channel_toggle(self, parent, key: str, name: str) -> tk.Frame:
        t = self.t
        # a chip takes focus (Tab) like a button: its ring turns accent, Space flips it
        f = tk.Frame(parent, highlightthickness=1, cursor="hand2", padx=sp("sm"), pady=sp("xs"),
                     takefocus=1, highlightcolor=t.c["accent"])  # fmt: skip
        sw = swatch(f, t, CHANNEL_COLOR.get(key, key))
        sw.pack(side="left", padx=(0, sp("sm")))
        lab = label(f, t, name, font="mono_xs", bg="surface2")
        lab.pack(side="left")
        self.channel_chips[key] = (f, sw, lab)

        def flip(_e=None):
            if self.scope.has(key):
                self.scope.toggle(key)
                self._paint_channels()
                if key == "fps":  # the title names the FPS pane
                    self._set_scope_title()
                self._set_scale(self.scope.scale_text())  # each pane fits what's shown

        for w in (f, sw, lab):
            w.bind("<Button-1>", flip)
        f.bind("<space>", flip)
        f.bind("<Return>", flip)
        return f

    def _paint_channels(self) -> None:
        """Lit when shown, dim when hidden, and inert when the capture has no data for it."""
        c = self.t.c
        for key, (f, sw, lab) in self.channel_chips.items():
            has = self.scope.has(key)
            on = has and self.scope.channels[key]
            bg = c["surface2"] if on else c["surface1"]
            f.configure(
                bg=bg,
                highlightbackground=c["text3" if on else "border_visible"],
                cursor="hand2" if has else "arrow",
                takefocus=1 if has else 0,
            )
            lab.configure(bg=bg, fg=c["text1" if on else "text3" if has else "text4"])
            lit = c[CHANNEL_COLOR.get(key, key)]
            sw.configure(bg=lit if on else c["text4" if has else "surface3"])

    # --- rendering ----------------------------------------------------------------------------

    def render_rail(self) -> None:
        t = self.t
        inner = self.list.inner
        for child in inner.winfo_children():
            child.destroy()
        self._rebuild_feed()
        self.count_label.configure(text=str(len(self.captures)))
        self.rail_metric = next((h.metric for h in self.feed if h.metric), None)
        self.col_value.configure(text=track(feed.metric_column(self.rail_metric).upper()))
        self._show_drag_hint(None)
        self.rail_order = []
        self.drop_targets: dict[tk.Widget, tuple] = {}
        if not self.captures:
            box = frame(inner, t)
            box.pack(fill="x", padx=sp("sm"), pady=sp("sm"))
            label(box, t, "No captures yet.", fg="text2").pack(anchor="w")
            label(
                box, t, "Each capture is saved here, newest first.", font="caption", fg="text3"
            ).pack(anchor="w", pady=(sp("2xs"), 0))
        folded = set(self.settings.get("collapsed") or [])
        shut_layers = set(self.settings.get("collapsed_baselines") or [])
        heading_guide = ("through", "border_visible")
        for i, h in enumerate(self.feed):
            shut = h.title in folded
            self._group_head(inner, h, shut, first=i == 0)
            if shut:
                continue
            for item in h.items:
                if not isinstance(item, feed.Layer):
                    self._rail_rows(inner, h, item, [heading_guide])
                    continue
                closed = item.id in shut_layers  # a baseline layer: its own guide, in REF
                self._layer_head(inner, h, item, closed)
                if closed:
                    continue
                for j, s in enumerate(item.rows):  # bound rows newest first, the baseline last
                    last = j == len(item.rows) - 1
                    lane = ("end" if last else "through", "ref_line")
                    self._rail_rows(inner, h, s, [heading_guide, lane], well=True)
                self._well_foot(inner)
        self._render_foot()

    def _rail_rows(self, parent, h: feed.Heading, s: feed.Setup, tree: list, well=False) -> None:
        """A row, and its runs under it when it's an open bundle. tree: one (mode, color) per
        level above the row: its guide runs "through", stops at this row ("end"), or was
        already ended above ("none")."""
        self.rail_order.append(s.key)
        self._rail_row(parent, h, s, tree, well=well)
        if not (s.is_bundle and s.bundle in (self.settings.get("open_bundles") or [])):
            return
        above = [("none" if mode == "end" else mode, color) for mode, color in tree]
        kids = list(reversed(s.children))  # newest first, like the list
        for i, c in enumerate(kids):
            self.rail_order.append(c.key)
            mode = "end" if i == len(kids) - 1 else "through"
            self._rail_row(parent, h, c, [*above, (mode, "border_visible")], well=well)

    # the list's columns: name | count | value | change against the base
    def _rail_widths(self) -> tuple[int, int]:
        """(value, change): wide enough for 9,999.9 FPS as printed (with its thousands
        separator: "1,021.8" was cut at both ends, design audit S4-02) and a two-digit change
        after its lamp."""
        sm, xs = self.t.fonts["mono_sm"], self.t.fonts["mono_xs"]
        return sm.measure("0,000.0"), px(8) + sp("xs") + xs.measure("-00.0%")

    @staticmethod
    def _list_inset() -> int:
        """The list's padding and its scrollbar gutter: what a row's width leaves out."""
        return sp("sm") + sp("2xs") + sp("sm") + px(6)

    def _group_head(self, parent, h: feed.Heading, shut: bool, first: bool = False) -> None:
        """A heading: the list's strongest line. Chevron (folds it), the game or group name in
        Plex Sans Medium (opens its profile, and looks selected while the profile is shown),
        the row count in mono; the metric only when it differs from the list's column head."""
        t = self.t
        shown = self.profile_key == h.key
        bg = "surface2" if shown else "background"
        if not first:  # a shelf rule between games and groups: the top level reads at a glance
            rule(parent, t).pack(fill="x", padx=(sp("sm"), sp("sm")), pady=(sp("sm_plus"), 0))
        head = tk.Frame(parent, bg=t.c[bg], cursor="hand2")
        head.pack(fill="x", pady=(sp("xs"), sp("2xs")))
        edge = tk.Frame(head, width=px(2), bg=t.c["accent"] if shown else t.c[bg])
        edge.pack(side="left", fill="y")
        chev = self._chevron(head, shut, bg)
        chev.pack(side="left", padx=(sp("sm"), sp("sm")))
        quiet = "text2" if shown else "text3"  # text3 falls under 4.5:1 on surface2
        own = h.metric and h.metric != getattr(self, "rail_metric", h.metric)
        _value_w, delta_w = self._rail_widths()
        if own:  # this heading's runs can't show the list's metric (no Reflex markers, say)
            right = silk(head, t, feed.metric_column(h.metric), bg=bg, fg=quiet)
            right.pack(side="right", padx=(0, sp("sm")))
            parts = [head, edge, right]
            used = right.winfo_reqwidth() + sp("sm")
        else:
            # the count under the change column and the unit under the values, so a number in
            # the list never stands without its unit (design audit S4-11)
            tall = t.fonts["mono_xs"].metrics("linespace")
            box = tk.Frame(head, bg=t.c[bg], width=delta_w, height=tall)
            box.pack(side="right", padx=(sp("sm"), sp("sm")))
            box.pack_propagate(False)
            right = label(box, t, str(len(h.setups)), font="mono_xs", fg=quiet, bg=bg)
            right.pack(side="right")
            # packed against the count's cell, the unit ends where the rows' values end
            unit = feed.metric_text(h.metric, 0.0)[1] if h.metric else ""
            ulab = label(head, t, unit, font="mono_xs", fg=quiet, bg=bg)
            ulab.pack(side="right")
            parts = [head, edge, box, right, ulab]
            used = 2 * sp("sm") + delta_w + ulab.winfo_reqwidth()
        if h.custom:  # the user's own group, not a game: says so, quietly
            kind = silk(head, t, "Group", bg=bg, fg=quiet)
            kind.pack(side="right", padx=(0, sp("sm")))
            parts.append(kind)
            used += kind.winfo_reqwidth() + sp("sm")
        room = (
            self.rail_w - self._list_inset() - px(2) - 2 * sp("sm") - px(CHEVRON) - used
            - sp("sm")
        )  # fmt: skip
        name = label(head, t, self._fit(h.title, "group", room), font="group", bg=bg)
        name.pack(side="left", pady=mid(t, "group", px(ROW_H)))
        parts.insert(2, name)
        chev.bind("<Button-1>", lambda _e, k=h.title: self.toggle_group(k))
        for wdg in parts:
            wdg.bind("<Button-1>", lambda _e, k=h.key: self.open_profile(k))
        for wdg in (*parts, chev):
            wdg.bind("<Button-3>", lambda e, hh=h: self._group_menu(e, hh))
        self.drop_targets[head] = ("heading", h, [head, name])

    @staticmethod
    def _tree_geo() -> tuple[int, int, int]:
        """(step, first, half): one 16px step a level, the heading's chevron 8px in, and half
        a chevron, where each level's guide runs."""
        return sp("md"), sp("sm"), px(CHEVRON) // 2

    # a baseline layer: a recessed surface1 well, indented one step, with its own REF guide
    def _well_x(self) -> int:
        """Where a baseline layer's well starts in a row's gutter: under the heading's name."""
        step, first, half = self._tree_geo()
        return first + step + half - sp("sm")

    def _tree_gap(self, parent, height: int, well: bool) -> None:
        """A few pixels between tree rows that keep the heading's guide unbroken (and the
        well's surface, inside a baseline layer)."""
        t = self.t
        h = px(height)
        c = tk.Canvas(parent, height=h, bg=t.c["background"], highlightthickness=0, bd=0)
        c.pack(fill="x")
        if well:
            c.create_rectangle(px(2) + self._well_x(), 0, 10**4, h, fill=t.c["surface1"],
                               outline="")  # fmt: skip
        _step, first, half = self._tree_geo()
        x = px(2) + first + half  # after the rows' 2px edge, under the heading's chevron
        c.create_line(x, 0, x, h, fill=t.c["border_visible"], width=1)

    def _well_foot(self, parent) -> None:
        self._tree_gap(parent, 4, well=True)
        self._tree_gap(parent, 4, well=False)

    def _layer_head(self, parent, h: feed.Heading, layer: feed.Layer, shut: bool) -> None:
        """A baseline layer's header: the top of its well. Chevron (folds it), the REF swatch
        and silk BASELINE (the compare view's stored reference), the baseline's name, and how
        many rows are measured against it. A click opens the baseline's page (every bound row
        against it); rows dropped here are bound to it."""
        t = self.t
        self._tree_gap(parent, 4, well=False)
        step, first, half = self._tree_geo()
        gutter_w = first + step + px(CHEVRON) + sp("sm")
        high = px(ROW_H)
        y0 = high // 2
        page = LAYER_PAGE + layer.id
        shown = self.profile_key == page  # its page fills the main column
        bg = "surface2" if shown else "surface1"
        row = tk.Frame(parent, bg=t.c[bg], cursor="hand2")
        row.pack(fill="x")
        edge = tk.Frame(row, width=px(2), bg=t.c["accent" if shown else "background"])
        edge.pack(side="left", fill="y")
        gutter = tk.Canvas(row, width=gutter_w, height=high, bg=t.c["background"],
                           highlightthickness=0, bd=0)  # fmt: skip
        gutter.pack(side="left")
        gutter.create_rectangle(self._well_x(), 0, gutter_w + px(2), high, fill=t.c[bg],
                                outline="", tags="well")  # fmt: skip
        gx = first + half
        gutter.create_line(gx, 0, gx, high, fill=t.c["border_visible"], width=1)
        cx = first + step + half
        if not shut:  # the layer's guide starts under its chevron
            gutter.create_line(cx, y0 + half, cx, high, fill=t.c["ref_line"], width=1)
        w = px(3)
        pts = (
            (cx - 1, y0 - w, cx + w - 1, y0, cx - 1, y0 + w)
            if shut
            else (cx - w, y0 - 1, cx, y0 + w - 1, cx + w, y0 - 1)
        )
        gutter.create_line(*pts, fill=t.c["text3"], width=max(1, px(1.5)), capstyle="projecting")
        sw = swatch(row, t, "ref")
        sw.pack(side="left", padx=(0, sp("sm")))
        quiet = "text2" if shown else "text3"  # text3 falls under 4.5:1 on surface2
        tag = silk(row, t, "Baseline", bg=bg, fg=quiet)
        tag.pack(side="left")
        count = label(row, t, str(len(layer.setups)), font="mono_xs", fg=quiet, bg=bg)
        count.pack(side="right", padx=(0, sp("sm")))
        base = layer.base
        font = "body_sm" if base.kind in feed.TYPED else "mono_sm"
        room = (
            self.rail_w - self._list_inset() - px(2) - gutter_w - px(8) - sp("sm")
            - tag.winfo_reqwidth() - px(48)
        )  # fmt: skip
        name = label(row, t, self._fit(base.name, font, room), font=font, fg="text2", bg=bg)
        name.pack(side="left", padx=(sp("sm"), 0), pady=mid(t, font, high))
        parts = [row, tag, count, name]

        def paint(hover: bool) -> None:
            if self.drag or shown:
                return
            col = t.c["surface2" if hover else bg]
            for wdg in parts:
                wdg.configure(bg=col)
            for wdg in (tag, count):
                wdg.configure(fg=t.c["text2" if hover else "text3"])
            gutter.itemconfigure("well", fill=col)

        def press(e) -> None:
            if e.widget is gutter and abs(e.x - cx) <= px(9):
                self.toggle_layer(layer.id)
            else:  # the baseline's page: every row bound to it, against it
                self.open_profile(page)

        for wdg in (*parts, gutter, edge, sw):
            wdg.bind("<Button-1>", press)
            wdg.bind("<Button-3>", lambda e, hh=h, la=layer: self._layer_menu(e, hh, la))
            wdg.bind("<Enter>", lambda _e: paint(True), add="+")
            wdg.bind("<Leave>", lambda _e: paint(False), add="+")
        self.drop_targets[row] = ("baseline", layer, [row, tag, name])

    def toggle_layer(self, layer_id: str, open_: bool | None = None) -> None:
        """Fold a baseline layer to its header, or open it (layers start open)."""
        shut = list(self.settings.get("collapsed_baselines") or [])
        now = layer_id not in shut
        if open_ is None:
            open_ = not now
        if open_ and not now:
            shut.remove(layer_id)
        elif not open_ and now:
            shut.append(layer_id)
        self.settings["collapsed_baselines"] = shut
        save_settings(self.settings)
        self.render_rail()

    def _chevron(self, parent, shut: bool, bg: str, color: str = "text3") -> tk.Canvas:
        """10px chevron, 1.5px stroke, square caps: right when shut, down when open."""
        t = self.t
        size = px(CHEVRON)
        chev = tk.Canvas(parent, width=size, height=size, bg=t.c[bg], highlightthickness=0, bd=0)
        c, w = size // 2, px(3)
        pts = (
            (c - 1, c - w, c + w - 1, c, c - 1, c + w)
            if shut
            else (c - w, c - 1, c, c + w - 1, c + w, c - 1)
        )
        chev.create_line(*pts, fill=t.c[color], width=max(1, px(1.5)), capstyle="projecting")
        return chev

    def toggle_group(self, heading: str) -> None:
        folded = list(self.settings.get("collapsed") or [])
        if heading in folded:
            folded.remove(heading)
        else:
            folded.append(heading)
        self.settings["collapsed"] = folded
        save_settings(self.settings)
        self.render_rail()

    def toggle_bundle(self, bundle: str, open_: bool | None = None) -> None:
        """Open a bundle to show its runs (as a tree under it), or close it."""
        opened = list(self.settings.get("open_bundles") or [])
        now = bundle in opened
        if open_ is None:
            open_ = not now
        if open_ and not now:
            opened.append(bundle)
        elif not open_ and now:
            opened.remove(bundle)
        self.settings["open_bundles"] = opened
        save_settings(self.settings)
        self.render_rail()

    def _wrap(self, text: str, font: str, width: int, lines: int = 2) -> list[str] | None:
        """Wrap text at spaces into at most `lines` lines of `width`; None if it won't fit."""
        f = self.t.fonts[font]
        out, cur = [], ""
        for word in text.split(" "):
            trial = f"{cur} {word}" if cur else word
            if f.measure(trial) <= width:
                cur = trial
                continue
            if not cur or f.measure(word) > width:
                return None  # a word longer than a line
            out.append(cur)
            cur = word
        out.append(cur)
        return out if len(out) <= lines else None

    def _row_lines(self, s: feed.Setup, font: str, width: int) -> list[str]:
        """A row's name as one line, or two when it's long (benchmark names often carry the
        settings). Only when two lines aren't enough is it shortened: a change drops its old
        value first, then the last line ends with an ellipsis."""
        name = s.name
        if self.t.fonts[font].measure(name) <= width:
            return [name]
        most = 3 if s.kind in feed.TYPED else 2  # the user's own names get a third line
        change = s.kind in ("settings", "system")
        wrapped = self._wrap(self._keep_together(name) if change else name, font, width, most)
        if wrapped:
            return [w.replace("\u00a0", " ") for w in wrapped]
        short = self._row_name(s, font, 10**6)  # the change without its old value
        if short != name:
            left, _, right = short.partition(" → ")
            for cand in (short, f"{left} → {right.replace(' more', '')}"):
                wrapped = self._wrap(self._keep_together(cand), font, width)
                if wrapped:
                    return [w.replace("\u00a0", " ") for w in wrapped]
        out, rest = [], name
        f = self.t.fonts[font]
        while rest and len(out) < most - 1:  # fill each line; the last one ends with "…"
            first, tail = rest, ""
            while first and f.measure(first) > width:
                first, _, word = first.rpartition(" ")
                tail = f"{word} {tail}".strip()
            if not first:  # one word longer than a line
                break
            out.append(first)
            rest = tail
        return [*out, self._fit(rest, font, width)] if rest else out

    @staticmethod
    def _keep_together(name: str) -> str:
        """A change name with no-break spaces in "4 → 2" and "+2 more", so a wrap falls only
        between the key and its values ("msaa_samples" / "4 → 2")."""
        left, arrow, right = name.partition(" → ")
        if not arrow:
            return name
        key, _, old = left.rpartition(" ")
        nb = "\u00a0"
        return f"{key} {old}{nb}→{nb}{right.replace(' ', nb)}" if key else name

    def _row_name(self, s: feed.Setup, font: str, width: int) -> str:
        """A row's name cut to fit. A change keeps its new value: the old one goes first
        ("shadow_quality → 1"), then "+2 more" shortens to "+2", then the key is cut."""
        name = s.name
        if s.kind not in ("settings", "system"):
            return self._fit(name, font, width)
        if width < 10**6 and self.t.fonts[font].measure(name) <= width:
            return name
        left, arrow, right = name.partition(" → ")
        if arrow:
            key = left.rsplit(" ", 1)[0] if " " in left else left
            for tail in (right, right.replace(" more", "")):
                if self.t.fonts[font].measure(f"{key} → {tail}") <= width:
                    return f"{key} → {tail}"
            tail = right.replace(" more", "")
            room = width - self.t.fonts[font].measure(f" → {tail}")
            return f"{self._fit(key, font, room)} → {tail}"
        return self._fit(name, font, width)

    def _fit(self, text: str, font: str, width: int) -> str:
        """Cut text to a pixel width with an ellipsis (Tk labels don't)."""
        f = self.t.fonts[font]
        if f.measure(text) <= width:
            return text
        while text and f.measure(text + "…") > width:
            text = text[:-1]
        return text.rstrip() + "…"

    def _rail_row(
        self, parent, h: feed.Heading, s: feed.Setup, tree: list, well: bool = False
    ) -> None:
        """One row: tree, name, ×runs, the goal's number, the change against its base.

        The tree, like a layers panel: a heading's rows (single runs and bundles alike) sit one
        step in under it, with a guide line under the heading's chevron; a baseline layer's rows
        one more step in, inside its well, with a REF guide and a tick each; an open bundle's
        runs one more step in, with a guide under the bundle's chevron and a tick each. A
        bundle's own chevron sits at its step, so names at one level line up.
        """
        t = self.t
        key = s.key
        child = s.parent is not None
        level = len(tree)
        sel = key in self.selected and not self.on_page
        base_bg = "surface1" if well else "background"
        bg = "surface2" if sel else base_bg
        row = tk.Frame(parent, bg=t.c[bg], cursor="hand2")
        row.pack(fill="x")
        # one yellow edge: on the row the main column shows. Two compared rows both keep it
        # (A and B are both shown); in a larger selection the others get a neutral edge
        lit = sel and (len(self.selected) <= 2 or key == self.selected[-1])
        edge_bg = "accent" if lit else "border_visible" if sel else "background"
        edge = tk.Frame(row, width=px(2), bg=t.c[edge_bg])
        edge.pack(side="left", fill="y")
        value_w, delta_w = self._rail_widths()
        widgets: list[tk.Widget] = [row]

        # the name first: it decides the row's height (one line, or two when it's long)
        font = "body_sm" if s.kind in feed.TYPED else "mono_sm"  # keys and times are mono
        # text3 falls under 4.5:1 on surface2: a selected or hovered row lifts its quiet parts
        quiet = "text2" if key in self.selected and not self.on_page else "text3"
        soft: list[tk.Label] = []  # the parts that are text3 at rest
        fg = quiet if child else "text1" if s.kind in feed.NAMED else "text2"
        step, first, half = self._tree_geo()  # the heading's chevron starts 8px in
        gutter_w = first + step * level + px(CHEVRON) + sp("sm")  # a chevron and an 8px gap
        count_w = t.fonts["mono_xs"].measure(s.count_text) + sp("sm") if s.count_text else 0
        room = (
            self.rail_w - self._list_inset() - px(2) - gutter_w - value_w - sp("xs") - delta_w
            - 2 * sp("sm") - count_w
        )  # fmt: skip
        lines = self._row_lines(s, font, room)
        line_h = t.fonts[font].metrics("linespace")
        tall = t.fonts["mono_sm"].metrics("linespace")
        pad = max(0, (px(ROW_H) - line_h) // 2)  # one line centred in a 28px row
        high = line_h * len(lines) + max(0, px(ROW_H) - line_h)  # a line height more a line
        y0 = pad + line_h // 2  # the first line's middle: chevron, tick and numbers line up
        cell_top = pad + (line_h - tall) // 2

        # the gutter: one 16px step per level; guides at the chevron centres of the levels above
        gutter = tk.Canvas(row, width=gutter_w, height=high, bg=t.c[bg], highlightthickness=0,
                           bd=0)  # fmt: skip
        gutter.pack(side="left", anchor="n")
        widgets.append(gutter)
        if well and not sel:  # the layer's well starts under the heading's name
            gutter.configure(bg=t.c["background"])
            gutter.create_rectangle(self._well_x(), 0, gutter_w + px(2), high,
                                    fill=t.c[base_bg], outline="", tags="well")  # fmt: skip
        for k, (mode, color) in enumerate(tree):  # under the heading's chevron, then deeper
            x = first + half + step * k
            if mode != "none":
                bottom = y0 if mode == "end" else high
                gutter.create_line(x, 0, x, bottom, fill=t.c[color], width=1)
        if level > 1:  # a tick from the guide of the level above to the row
            mode, color = tree[-1]
            x = first + half + step * (level - 1)
            end = gutter_w - px(2) if child else first + step * level - 1  # short of the slot
            gutter.create_line(x, y0, end, y0, fill=t.c[color], width=1)
        if s.is_bundle:  # its chevron at its own step, under the name of the level above
            opened = s.bundle in (self.settings.get("open_bundles") or [])
            c, w = first + step * level + half, px(3)
            pts = (
                (c - 1, y0 - w, c + w - 1, y0, c - 1, y0 + w)
                if not opened
                else (c - w, y0 - 1, c, y0 + w - 1, c + w, y0 - 1)
            )
            gutter.create_line(*pts, fill=t.c["text3"], width=max(1, px(1.5)),
                               capstyle="projecting")  # fmt: skip
        if sel and len(self.selected) == 2:  # A and B on the heading's guide
            mark = "A" if s.trace_folder == self.compare_pair()[0][0] else "B"
            x = first + half
            tall_ab = t.fonts["mono_xs"].metrics("linespace") // 2
            gutter.create_rectangle(x - half, y0 - tall_ab, x + half, y0 + tall_ab,
                                    fill=t.c[bg], outline="")  # fmt: skip
            gutter.create_text(x, y0, text=mark, fill=t.c["text1"], font=t.fonts["mono_xs"])
        chev = None

        def cell(width: int, pad: tuple[int, int]) -> tk.Frame:
            box = tk.Frame(row, bg=t.c[bg], width=width, height=tall)
            box.pack(side="right", padx=pad, anchor="n", pady=(cell_top, 0))
            box.pack_propagate(False)
            widgets.append(box)
            return box

        # right to left: the numbers keep their columns, the name takes what's left
        delta = cell(delta_w, (sp("sm"), sp("sm")))
        if child:  # a counted run: its difference from the bundle; a left-out one: a lamp
            out = s.status == "out"
            w = label(delta, t, "out" if out else s.change, font="mono_xs",
                      fg="text2" if out else quiet, bg=bg)  # fmt: skip
            w.pack(side="right")
            if not out:
                soft.append(w)
            if out:
                Lamp(delta, t, "warn", bg=bg).pack(side="right", padx=(0, sp("xs")))
        elif s.status == "base":
            w = silk(delta, t, "Base", bg=bg, fg=quiet)
            w.pack(side="right")
            soft.append(w)
        elif s.status == "na":  # read, so text3 (text4 is for what's disabled)
            w = label(delta, t, "n/a", font="mono_xs", fg=quiet, bg=bg)
            w.pack(side="right")
            soft.append(w)
        elif s.status != "alone":  # the lamp carries the status, the number stays neutral
            lamp = {"better": "ok", "worse": "warn"}.get(s.status, "idle")
            w = label(delta, t, s.change, font="mono_xs", bg=bg,
                      fg=quiet if s.status == "same" else "text2")  # fmt: skip
            w.pack(side="right")
            if s.status == "same":
                soft.append(w)
            Lamp(delta, t, lamp, bg=bg).pack(side="right", padx=(0, sp("xs")))
        num, _unit = feed.metric_text(h.metric, s.value) if h.metric else ("---", "")
        value = cell(value_w, (sp("xs"), 0))
        dim = s.value is None or child
        w = label(value, t, num, font="mono_sm", fg=quiet if dim else "text1", bg=bg)
        w.pack(side="right")
        if dim:
            soft.append(w)
        # what the user named or changed is text1; a time (nothing named) text2; a run text3
        name = label(row, t, "\n".join(lines), font=font, bg=bg, anchor="nw", fg=fg,
                     justify="left")  # fmt: skip
        name.pack(side="left", anchor="n", pady=(pad, max(0, px(ROW_H) - line_h - pad)))
        widgets.append(name)
        if child:
            soft.append(name)
        if s.count_text:  # ×3 right after the name's first line, quiet
            cnt = label(row, t, s.count_text, font="mono_xs", bg=bg, fg=quiet)
            soft.append(cnt)
            xs = t.fonts["mono_xs"].metrics("linespace")
            cnt.pack(
                side="left", anchor="n", padx=(sp("sm"), 0), pady=(pad + (line_h - xs) // 2, 0)
            )
            widgets.append(cnt)

        def paint(hover: bool) -> None:
            if sel or self.drag:
                return
            col = t.c["surface2" if hover else base_bg]
            for wdg in widgets:
                wdg.configure(bg=col)
                for c in wdg.winfo_children():
                    if not isinstance(c, Lamp):
                        c.configure(bg=col)
            if well:  # the gutter left of the well stays the housing's
                gutter.configure(bg=t.c["surface2" if hover else "background"])
                gutter.itemconfigure("well", fill=col)
            edge.configure(bg=t.c["surface2"] if hover else t.c["background"])
            for wdg in soft:
                wdg.configure(fg=t.c["text2" if hover else "text3"])

        def press(e, k=key) -> None:
            # a bundle's chevron (in the gutter) opens it; anywhere else starts a click or drag
            hit = first + step * level + half
            if e.widget is gutter and s.is_bundle and abs(e.x - hit) <= px(9):
                self.drag = None
                self.toggle_bundle(s.bundle)
                return
            self._drag_start(e, k)

        for wdg in [*widgets, *(c for w in widgets for c in w.winfo_children())]:
            if wdg is chev:
                continue
            wdg.bind("<ButtonPress-1>", press)
            wdg.bind("<B1-Motion>", self._drag_move)
            wdg.bind("<ButtonRelease-1>", self._drag_end)
            wdg.bind("<Control-Button-1>", lambda _e, k=key: self.select(k, add=True))
            wdg.bind("<Shift-Button-1>", lambda _e, k=key: self.select(k, add=True))
            wdg.bind("<Double-1>", lambda _e, f=s.folder: _open(f))
            wdg.bind("<Button-3>", lambda e, hh=h, ss=s: self._row_menu(e, hh, ss))
            wdg.bind("<Enter>", lambda _e: paint(True), add="+")
            wdg.bind("<Leave>", lambda _e: paint(False), add="+")
        self.drop_targets[row] = ("row", s, [row, edge])

    # --- dragging rows: bundle, unbundle, move between groups ------------------------------------

    def _drag_start(self, e, key: Path) -> None:
        self.drag = {"key": key, "x": e.x_root, "y": e.y_root, "moving": False, "lit": None}

    def _drop_target(self, x: int, y: int) -> tuple | None:
        w = self.root.winfo_containing(x, y)
        while w is not None:
            if w in self.drop_targets:
                return self.drop_targets[w]
            w = getattr(w, "master", None)
        return None

    def _drag_move(self, e) -> None:
        d = self.drag
        if not d:
            return
        if not d["moving"]:
            if abs(e.x_root - d["x"]) + abs(e.y_root - d["y"]) < px(6):
                return
            d["moving"] = True
        target = self._drop_target(e.x_root, e.y_root)
        if d["lit"] is not None and (target is None or target[1] is not d["lit"][0]):
            self._light(None)
        action = self.drop_action(d["key"], target) if target else None
        if action and (d["lit"] is None or d["lit"][0] is not target[1]):
            self._light(target)
        self._show_drag_hint(action[0] if action else "Drop on a run, a bundle or a heading")

    def _show_drag_hint(self, text: str | None) -> None:
        """While a row is dragged, the column heads make room for what the drop will do."""
        try:
            if text:
                self.col_value.pack_forget()
                self.col_delta.pack_forget()
                self.drag_hint.configure(text=self._fit(text, "mono_xs", self.rail_w - px(110)))
                self.drag_hint.pack(side="right")
            else:
                self.drag_hint.pack_forget()
                if not self.col_delta.winfo_manager():
                    self.col_delta.pack(side="right", padx=self.col_pad)
                    self.col_value.pack(side="right")
        except (tk.TclError, AttributeError):
            pass

    def _light(self, target: tuple | None) -> None:
        """Show (or clear) where a dragged row would land: a 1px text1 ring laid over its edges,
        a row's, a heading's or a baseline header's (neutral: yellow is the trace, the primary
        button, focus and the selected row's edge, design decision A)."""
        d, t = self.drag, self.t
        if d is None:
            return
        for w, opts in d.get("undo") or []:
            try:
                w.configure(**opts)
            except tk.TclError:
                pass
        for bar in d.get("bars") or []:
            bar.destroy()
        d["undo"], d["bars"], d["lit"] = [], [], None
        if target is None:
            return
        _kind, thing, parts = target
        row = parts[0]  # laid over the edges: no layout shift, guides unbroken
        for place in (
            {"x": 0, "y": 0, "relwidth": 1, "height": 1},
            {"x": 0, "rely": 1, "y": -1, "relwidth": 1, "height": 1},
            {"x": 0, "y": 0, "width": 1, "relheight": 1},
            {"relx": 1, "x": -1, "y": 0, "width": 1, "relheight": 1},
        ):
            bar = tk.Frame(row, bg=t.c["text1"], bd=0, highlightthickness=0)
            bar.place(**place)
            d.setdefault("bars", []).append(bar)
        d["lit"] = (thing,)

    def _drag_end(self, e) -> None:
        d, self.drag = self.drag, None
        if not d:
            return
        if not d["moving"]:  # a click
            self.select(d["key"], add=False)
            return
        target = self._drop_target(e.x_root, e.y_root)
        action = self.drop_action(d["key"], target) if target else None
        if action:
            action[1]()
        else:
            self.render_rail()  # clears the highlight and the hint

    def drop_action(self, key: Path, target: tuple | None):
        """(what it does, do it) for dropping the row `key` on a target, or None.

        On a run or a bundle of the same game: bundle them (the runs join the target's baseline
        layer, if it has one). On a baseline's header: bind it to that baseline (a bundle's run
        leaves its bundle; one of the layer's own bundles' runs only leaves the bundle). On its
        own heading: straight under the heading, out of its bundle and its baseline. On another
        group's heading: move it there. On its game's heading: take it out of its group. A
        bundle moves whole; a baseline with rows moves with its rows.
        """
        s = self.setups.get(key)
        if s is None or target is None:
            return None
        if key in self.selected and len(self.selected) > 1:
            return self._drop_many(target)
        kind, thing, _ = target
        top = s.parent or s  # where the dragged row lives now
        held = top.is_baseline and top.layer.setups and s.parent is None  # carries its layer
        if kind == "row":
            dst = thing.parent or thing
            if dst is top or exe_of(dst) != exe_of(s) or held:
                return None
            return (f"Bundle with {dst.name}", lambda: self.bundle_rows(s, dst))
        if kind == "baseline":
            layer: feed.Layer = thing
            if exe_of(s) != exe_of(layer.base) or held:
                return None
            if s.parent is not None and top.layer is layer:
                return ("Take out of the bundle", lambda: self.unbundle_runs([s]))
            if s.parent is None and s.layer is layer:
                return None
            return (f"Measure against {layer.base.name}", lambda: self.bind_rows([s], layer))
        h: feed.Heading = thing
        names = feed.game_names(self.captures)
        game = feed.game_of(s.runs[0][1], names)
        if s.heading == h.key:
            if s.parent is not None:
                return ("Take out of the bundle", lambda: self.lift_rows([s]))
            if s.bound:
                return ("Take out of the baseline", lambda: self.lift_rows([s]))
            return None
        if held:  # a baseline moves with the rows measured against it
            rows = top.layer.folders
            if h.custom:
                return (f"Move the baseline to {h.title}",
                        lambda: self.move_to_group(rows, h.title))  # fmt: skip
            if h.key == f"game:{game}":
                return (f"Baseline out of the group, under {h.title}",
                        lambda: self.move_to_group(rows, None))  # fmt: skip
            return None
        if h.custom:
            return (f"Move to {h.title}", lambda: self._move_rows(s, h.title))
        if h.key == f"game:{game}":
            return (f"Out of the group, under {h.title}", lambda: self._move_rows(s, None))
        return None

    def _drop_many(self, target: tuple):
        """Dropping several selected rows: on a run or bundle of the same game, bundle them all
        with it; on a baseline's header, bind them to it; on a group's heading, move them there;
        on their game's heading, back under it (out of bundles and baselines)."""
        rows = [r for r in self.selected_rows()
                if not (r.parent is None and r.is_baseline and r.layer.setups)]  # fmt: skip
        kind, thing, _ = target
        n = len(rows)
        if not rows:
            return None
        if kind == "row":
            dst = thing.parent or thing
            if any(exe_of(r) != exe_of(dst) for r in rows):
                return None
            others = [r for r in rows if (r.parent or r) is not dst]
            if not others:
                return None
            return (f"Bundle {n} with {dst.name}", lambda: self.bundle_many([dst, *others]))
        if kind == "baseline":
            layer: feed.Layer = thing
            if any(exe_of(r) != exe_of(layer.base) for r in rows):
                return None
            new = [r for r in rows if not (r.parent is None and r.layer is layer)]
            if not new:
                return None
            return (f"Measure {len(new)} against {layer.base.name}",
                    lambda: self.bind_rows(new, layer))  # fmt: skip
        h: feed.Heading = thing
        if h.custom and any(r.heading != h.key or r.parent is not None for r in rows):
            return (f"Move {n} to {h.title}", lambda: self.move_rows_to(rows, h.title))
        names = feed.game_names(self.captures)
        same_game = all(f"game:{feed.game_of(r.runs[0][1], names)}" == h.key for r in rows)
        moves = any(r.heading != h.key or r.parent is not None or r.bound for r in rows)
        if same_game and moves:  # out of a group, a bundle or a baseline
            return (f"Move {n} under {h.title}", lambda: self.move_rows_to(rows, None))
        return None

    # --- writing the user's organizing into result.json -------------------------------------------

    def _write_user(self, changes: list[tuple[list[Path], dict]]) -> None:
        """Several _save_user() writes, then one redraw."""
        failed = total = 0
        for folders, fields in changes:
            for folder in folders:
                total += 1
                try:
                    updated = capture.save_user(folder, **fields)
                except (OSError, ValueError):
                    failed += 1
                    continue
                self.captures = [(f, updated if f == folder else r) for f, r in self.captures]
        self.render_rail()
        self.render_main()
        self.kick_share()
        if failed:
            self.show_note(f"Couldn't save {failed} of {total}.", "", level="error")

    def _repoint(self, leaving: set[Path]) -> list[tuple[list[Path], dict]]:
        """A baseline is named after one of its runs. When that run leaves the baseline's
        bundle (taken out, bound elsewhere, deleted), the layer takes the name of a run that
        stays, so its rows stay bound. self.renamed maps the old names to the new."""
        out = []
        self.renamed: dict[str, str] = {}
        for h in self.feed:
            for layer in h.layers:
                ids = {f for f in layer.base.folders if f.name == layer.id}
                if not ids & leaving:
                    continue
                stay = [f for f in layer.base.folders if f not in leaving]
                if stay:  # every run of the layer; a run moving out is rewritten after this
                    out.append((layer.folders, {"baseline": stay[0].name}))
                    self.renamed[layer.id] = stay[0].name
        return out

    def make_baseline(self, s: feed.Setup) -> None:
        """Make a row the reference for a session: rows bound to it sit under it."""
        top = s.parent or s
        self.toggle_layer(top.runs[0][0].name, True)
        self._write_user(
            self._repoint(set(top.folders)) + [(top.folders, {"baseline": top.runs[0][0].name})]
        )
        self.select(top.key, add=False)

    def release_layer(self, layer: feed.Layer) -> None:
        """No baseline any more: its rows go back to being named after the row before them."""
        self._write_user([(layer.folders, {"baseline": None})])

    def bind_rows(self, rows: list[feed.Setup], layer: feed.Layer) -> None:
        """Measure rows against a baseline: they move into its layer (and its heading). A run
        picked out of a bundle leaves the bundle."""
        group = summary.group(layer.base.runs[0][1])
        whole = [f for r in rows if r.parent is None for f in r.folders]
        loose = [f for r in rows if r.parent is not None for f in r.folders if f not in whole]
        changes = self._repoint(set(whole) | set(loose))
        fields = {"baseline": self.renamed.get(layer.id, layer.id), "group": group}
        changes += [(whole, fields)] if whole else []
        changes += [(loose, {**fields, "bundle": None})] if loose else []
        self.toggle_layer(layer.id, True)
        self._write_user(changes)

    def lift_rows(self, rows: list[feed.Setup]) -> None:
        """Rows straight under their heading: out of their bundle and their baseline."""
        folders = [f for r in rows for f in r.folders]
        loose = [f for r in rows if r.parent is not None for f in r.folders]
        changes = self._repoint(set(folders))
        changes += [(folders, {"baseline": None})]
        changes += [(loose, {"bundle": None})] if loose else []
        self._write_user(changes)

    def unbundle_runs(self, rows: list[feed.Setup]) -> None:
        """Runs out of their bundle; inside a baseline layer they stay bound to it."""
        folders = [f for r in rows for f in r.folders]
        self._write_user(self._repoint(set(folders)) + [(folders, {"bundle": None})])

    def bundle_rows(self, s: feed.Setup, dst: feed.Setup) -> None:
        """Put a row's runs (a run, or a whole bundle) in another row's bundle, and in its
        baseline layer if it's in one."""
        bundle = dst.bundle or dst.runs[0][0].name
        group = summary.group(dst.runs[0][1])
        folders = [f for f in dst.folders if dst.bundle is None] + s.folders
        changes = self._repoint(set(s.folders))
        layer = self.renamed.get(dst.layer.id, dst.layer.id) if dst.layer else None
        changes.append((folders, {"bundle": bundle, "group": group, "baseline": layer}))
        self.toggle_bundle(bundle, True)
        self._write_user(changes)
        self._open_bundle(bundle)

    def _open_bundle(self, bundle: str) -> None:
        """Select a bundle just made or added to. Without a label it is saved with the one
        change it is named after (feed.auto_label), so the name stays with its runs."""
        found = next(
            (r for h in self.feed for r in h.setups if r.bundle == bundle and r.is_bundle), None
        )
        if found is None:
            return
        name = feed.auto_label(found)
        if name:
            self._write_user([(found.folders, {"label": name})])
        self.select(found.key, add=False)

    def unbundle(self, s: feed.Setup) -> None:
        """A bundle back to single runs (each keeps its baseline), or a run out of its bundle."""
        if s.parent is not None:
            self.unbundle_runs([s])
        else:
            self._save_user(s.folders, bundle=None)

    def _move_rows(self, s: feed.Setup, group: str | None) -> None:
        """Move a row to a group (None: back under its game). A run leaves its bundle, and a
        bound row its baseline (the baseline stays where it is)."""
        fields: dict = {"group": group}
        if s.parent is not None:
            fields["bundle"] = None
        if s.parent is not None or s.bound:
            fields["baseline"] = None
        self._write_user(self._repoint(set(s.folders)) + [(s.folders, fields)])

    def _row_menu(self, event, h: feed.Heading, s: feed.Setup) -> None:
        m = self._menu()
        key, folder = s.key, s.folder
        if s.parent is not None:  # a run inside a bundle
            m.add_command(label="Open folder", command=lambda: _open(folder))
            m.add_command(
                label="Copy this run's report",
                command=lambda: self._copy_report_of(folder, True),
            )
            m.add_cascade(label="Benchmark", menu=self._benchmark_menu(m, [folder]))
            m.add_separator()
            m.add_command(label="Take out of the bundle", command=lambda: self.unbundle(s))
            m.add_command(label="Delete this run…", command=lambda: self.ask_delete([folder]))
            try:
                m.tk_popup(event.x_root, event.y_root)
            finally:
                m.grab_release()
            return
        if key in self.selected and len(self.selected) > 2:
            self._many_menu(event)
            return
        other = [k for k in self.selected if k != key]
        # with two rows selected and the click on one of them, group and delete act on both
        rows = [s]
        if key in self.selected:
            rows = [self.setups[k] for k in self.selected if k in self.setups]
        targets = [f for r in rows for f in r.folders]
        many = f" ({len(targets)} runs)" if len(targets) > 1 else ""
        m.add_command(label="Open folder", command=lambda: _open(folder))
        m.add_command(label="Copy report", command=lambda: self._copy_report_of(key))
        m.add_separator()
        m.add_command(label="Rename…", command=lambda: self.rename_capture(key))
        m.add_command(
            label="Set as base",
            command=lambda: self.set_base(h, s),
            state="disabled" if s.status == "base" or s.layer is not None else "normal",
        )
        mine = self._chosen_setup(h) is s
        m.add_command(
            label="Stop using as my settings" if mine else "Use as my settings",
            command=lambda: self.choose_settings(h, None if mine else s),
        )
        m.add_separator()
        if s.is_baseline:
            m.add_command(label="Release the baseline", command=lambda: self.release_layer(s.layer))
        else:
            m.add_command(label="Make baseline", command=lambda: self.make_baseline(s))
            m.add_cascade(label="Measure against", menu=self._baseline_menu(m, h, rows))
        m.add_separator()
        mate = self.setups.get(other[-1]) if other else None
        mate = (mate.parent or mate) if mate else None
        can = mate is not None and mate is not s and exe_of(mate) == exe_of(s)
        m.add_command(
            label=f"Bundle with {self._fit(mate.name, 'body_sm', px(200))}" if can else
            "Bundle with selected",
            command=lambda: self.bundle_rows(s, mate),
            state="normal" if can else "disabled",
        )  # fmt: skip
        if s.is_bundle:
            m.add_command(label="Unbundle", command=lambda: self.unbundle(s))
        sub = self._menu(m)
        for g in self.custom_groups():
            sub.add_command(label=g, command=lambda g=g: self.move_to_group(targets, g))
        if self.custom_groups():
            sub.add_separator()
        sub.add_command(label="New group…", command=lambda: self.ask_group(targets))
        sub.add_command(
            label="Back under its game",
            command=lambda: self.move_to_group(targets, None),
            state="normal" if any(self._group_of(f) for f in targets) else "disabled",
        )
        m.add_cascade(label="Move to group", menu=sub)
        m.add_cascade(label="Benchmark", menu=self._benchmark_menu(m, targets))
        m.add_separator()
        m.add_command(
            label="Compare with selected",
            command=lambda: self._compare_with(key),
            state="normal" if other else "disabled",
        )
        m.add_separator()
        m.add_command(label=f"Delete{many}…", command=lambda: self.ask_delete(targets))
        try:
            m.tk_popup(event.x_root, event.y_root)
        finally:
            m.grab_release()

    def _many_menu(self, event) -> None:
        """The menu for three or more selected rows: what acts on all of them at once."""
        m = self._menu()
        rows = self.selected_rows()
        folders = self.selected_folders()
        runs = f"{len(folders)} run{'s' if len(folders) != 1 else ''}"
        # a title someone reads: a normal entry in text2 that does nothing, not a disabled one
        # (text4 is for what can't be used; design audit S2-06)
        m.add_command(
            label=f"{len(rows)} selected · {runs}",
            foreground=self.t.c["text2"],
            activeforeground=self.t.c["text2"],
            activebackground=self.t.c["surface1"],
        )
        m.add_separator()
        can = len({exe_of(r) for r in rows}) == 1 and len({id(r.parent or r) for r in rows}) > 1
        m.add_command(
            label="Bundle the selected", command=lambda: self.bundle_many(rows),
            state="normal" if can else "disabled",
        )  # fmt: skip
        m.add_command(
            label="Take out of their bundles",
            command=lambda: self._save_user(folders, bundle=None),
            state="normal" if any(r.is_bundle or r.parent for r in rows) else "disabled",
        )
        m.add_cascade(label="Benchmark", menu=self._benchmark_menu(m, folders))
        heads = {r.heading for r in rows}
        here = self.heading_for(next(iter(heads))) if len(heads) == 1 else None
        m.add_cascade(
            label="Measure against",
            menu=self._baseline_menu(m, here, rows) if here else self._menu(m),
            state="normal" if here and here.layers else "disabled",
        )
        sub = self._menu(m)
        for g in self.custom_groups():
            sub.add_command(label=g, command=lambda g=g: self.move_rows_to(rows, g))
        if self.custom_groups():
            sub.add_separator()
        sub.add_command(label="New group…", command=lambda: self.ask_group(folders),
                        accelerator="Ctrl+G")  # fmt: skip
        sub.add_command(
            label="Back under their games",
            command=lambda: self.move_rows_to(rows, None),
            state="normal" if any(self._group_of(f) for f in folders) else "disabled",
        )
        m.add_cascade(label="Move to group", menu=sub)
        m.add_separator()
        m.add_command(label=f"Delete {runs}…", command=lambda: self.ask_delete(folders),
                      accelerator="Del")  # fmt: skip
        try:
            m.tk_popup(event.x_root, event.y_root)
        finally:
            m.grab_release()

    def bundle_many(self, rows: list[feed.Setup]) -> None:
        """Put every selected row's runs in one bundle: the oldest row's, if it is one. The
        bundle sits in that row's baseline layer, if it's in one."""
        tops: list[feed.Setup] = []
        for r in rows:
            top = r.parent or r
            if top not in tops:
                tops.append(top)
        dst = min(tops, key=lambda r: r.runs[0][1]["capture"].get("started") or "")
        bundle = dst.bundle or dst.runs[0][0].name
        group = summary.group(dst.runs[0][1])
        folders = list(dict.fromkeys(f for r in tops for f in r.folders))
        moving = {f for r in tops if r is not dst for f in r.folders}
        changes = self._repoint(moving)
        layer = self.renamed.get(dst.layer.id, dst.layer.id) if dst.layer else None
        changes.append((folders, {"bundle": bundle, "group": group, "baseline": layer}))
        self.toggle_bundle(bundle, True)
        self._write_user(changes)
        self._open_bundle(bundle)

    def move_rows_to(self, rows: list[feed.Setup], group: str | None) -> None:
        """Move rows to a group (None: back under their games). A bundle moves whole; a run
        picked out of a bundle leaves it; a bound row leaves its baseline, and a baseline takes
        its rows along."""
        whole: list[Path] = []
        lifted: list[Path] = []
        loose: list[Path] = []
        for r in rows:
            if r.parent is not None:
                loose += [f for f in r.folders if f not in loose]
            elif r.is_baseline:
                whole += [f for f in r.layer.folders if f not in whole]
            elif r.bound:
                lifted += [f for f in r.folders if f not in lifted]
            else:
                whole += [f for f in r.folders if f not in whole]
        whole = [f for f in whole if f not in loose and f not in lifted]
        lifted = [f for f in lifted if f not in loose and f not in whole]
        changes = self._repoint(set(loose))
        changes += [(whole, {"group": group})] if whole else []
        changes += [(lifted, {"group": group, "baseline": None})] if lifted else []
        changes += [(loose, {"group": group, "bundle": None, "baseline": None})] if loose else []
        self._write_user(changes)

    def _baseline_menu(self, parent: tk.Menu, h: feed.Heading, rows: list[feed.Setup]) -> tk.Menu:
        """Bind rows to one of the heading's baselines (a tick on the one they all have), or to
        none. A baseline with rows of its own can't be bound."""
        sub = self._menu(parent)
        rows = [r for r in rows if not (r.parent is None and r.is_baseline and r.layer.setups)]
        game = {exe_of(r) for r in rows}
        have = {id((r.parent or r).layer) if r.parent is None else None for r in rows}
        layers = [la for la in h.layers if {exe_of(la.base)} == game]
        for la in layers:
            on = have == {id(la)}
            # the current baseline is read, not disabled: it keeps its tick and does nothing
            sub.add_command(
                label=("✓ " if on else "    ") + self._fit(la.base.name, "body_sm", px(260)),
                command=(lambda: None) if on else lambda la=la: self.bind_rows(rows, la),
                state="disabled" if not on and any(r is la.base for r in rows) else "normal",
            )
        if layers:
            sub.add_separator()
        sub.add_command(
            label="No baseline",
            command=lambda: self.lift_rows([r for r in rows if r.bound or r.parent]),
            state="normal" if any(r.bound for r in rows) else "disabled",
        )
        return sub

    def _layer_menu(self, event, h: feed.Heading, layer: feed.Layer) -> None:
        m = self._menu()
        n = len(layer.setups)
        m.add_command(label="Open the baseline's page",
                      command=lambda: self.open_profile(LAYER_PAGE + layer.id))  # fmt: skip
        m.add_command(label="Show the baseline run",
                      command=lambda: self.select(layer.base.key, False))  # fmt: skip
        m.add_command(label="Rename the baseline…",
                      command=lambda: self.rename_capture(layer.base.key))  # fmt: skip
        m.add_separator()
        rest = self._unbound(h, layer)
        m.add_command(
            label=f"Measure the rest of {h.title} against it ({len(rest)})",
            command=lambda: self.bind_rows(rest, layer),
            state="normal" if rest else "disabled",
        )
        m.add_command(
            label=f"Release the baseline ({n} row{'s' if n != 1 else ''} stay under {h.title})",
            command=lambda: self.release_layer(layer),
        )
        try:
            m.tk_popup(event.x_root, event.y_root)
        finally:
            m.grab_release()

    def _unbound(self, h: feed.Heading, layer: feed.Layer) -> list[feed.Setup]:
        """The heading's rows that no baseline holds and that can be measured against this one
        (same game, benchmark, display and about the same length): what "measure the rest
        against it" binds. Under a game heading that is the session's scene, not every run."""
        base = layer.base.result
        return [s for s in h.setups if s.layer is None and feed.comparable(base, s.result)]

    def _benchmark_menu(self, parent: tk.Menu, folders: list[Path]) -> tk.Menu:
        """Tag runs with a benchmark: an existing tag, a new one, or none. A tick marks the
        tag every one of these runs already has."""
        sub = self._menu(parent)
        have = {summary.benchmark(self.result_for(f)) for f in folders if self._has(f)}
        now = next(iter(have)) if len(have) == 1 else ""
        for g in self.benchmark_tags():
            sub.add_command(
                label=("✓ " if g == now else "    ") + g,
                command=lambda g=g: self._save_user(folders, benchmark=g),
            )
        if self.benchmark_tags():
            sub.add_separator()
        sub.add_command(label="New benchmark…", command=lambda: self.ask_benchmark(folders))
        sub.add_command(
            label="No benchmark",
            command=lambda: self._save_user(folders, benchmark=None),
            state="normal" if any(have) else "disabled",
        )
        return sub

    def _has(self, folder: Path) -> bool:
        return any(f == folder for f, _ in self.captures)

    def ask_benchmark(self, folders: list[Path]) -> None:
        runs = f"{len(folders)} runs" if len(folders) > 1 else "this run"
        text = TextDialog.ask(
            self,
            "Benchmark",
            f"The scene {runs} benchmarked, like a map or a built-in benchmark. Runs of one"
            " benchmark are measured against each other.",
            "",
            choices=self.benchmark_tags(),
        )
        if text is not None and text.strip():
            text = " ".join(text.split())
            same = next((g for g in self.benchmark_tags() if g.casefold() == text.casefold()), text)
            self._save_user(folders, benchmark=same)

    def _menu(self, parent=None) -> tk.Menu:
        t = self.t
        return Menu(
            parent or self.root, quiet=t.c["text4"], tearoff=0, bg=t.c["surface1"],
            fg=t.c["text1"], bd=1, relief="flat", activebackground=t.c["surface2"],
            activeforeground=t.c["text1"], disabledforeground=t.c["text4"],
            font=t.fonts["body_sm"], activeborderwidth=0,
        )  # fmt: skip

    def _group_menu(self, event, h: feed.Heading) -> None:
        m = self._menu()
        folders = [f for s in h.setups for f in s.folders]
        m.add_command(label="Open game profile", command=lambda: self.open_profile(h.key))
        m.add_separator()
        if h.custom:
            m.add_command(label="Rename group…", command=lambda: self.ask_group(folders, h.title))
            m.add_command(
                label="Ungroup (back under each game)",
                command=lambda: self.move_to_group(folders, None),
            )
        else:
            m.add_command(label="Move all to a group…", command=lambda: self.ask_group(folders))
        m.add_separator()
        m.add_command(
            label=f"Delete all {len(folders)} captures…",
            command=lambda: self.ask_delete(folders, h.title),
        )
        try:
            m.tk_popup(event.x_root, event.y_root)
        finally:
            m.grab_release()

    # --- the feed: setups, base, profile -------------------------------------------------------

    def goal_and_target(self) -> tuple[goals.Goal, int | None]:
        """The rail's goal; the target falls back to the newest capture's refresh rate."""
        goal = goals.get(self.goal_key())
        target = self.target_fps()
        if goal.key == "target" and not target:
            newest = self.captures[0][1] if self.captures else {}
            target = (goals.default_target(newest) if newest else None) or 60
        return goal, target

    def _rebuild_feed(self) -> None:
        goal, target = self.goal_and_target()
        self.feed = feed.build(self.captures, goal, target, self.settings.get("bases") or {})
        self.setups = {}
        for h in self.feed:
            for s in h.setups:
                self.setups[s.key] = s
                for c in s.children:  # a bundle's runs, each selectable on its own
                    self.setups[c.key] = c
        self.selected = [k for k in self.selected if k in self.setups]
        if (
            self.profile_key
            and not self.layer_for(self.profile_key)
            and not any(h.key == self.profile_key for h in self.feed)
        ):
            self.profile_key = None

    def setup_for(self, key: Path) -> feed.Setup | None:
        return self.setups.get(key)

    def heading_for(self, key: str) -> feed.Heading | None:
        return next((h for h in self.feed if h.key == key), None)

    def layer_for(self, key: str | None) -> tuple[feed.Heading, feed.Layer] | None:
        """The heading and baseline layer a page key ("baseline:<id>") stands for."""
        if not key or not key.startswith(LAYER_PAGE):
            return None
        lid = key[len(LAYER_PAGE) :]
        return next(((h, la) for h in self.feed for la in h.layers if la.id == lid), None)

    def view_for(self, key: Path) -> dict:
        """What a row stands for: a bundle's runs combined, or the one run."""
        s = self.setups.get(key)
        return s.result if s else self.result_for(key)

    def folder_of(self, key: Path) -> Path:
        """A real folder for a row: a bundle's newest run."""
        s = self.setups.get(key)
        return s.folder if s else key

    def _pin(self, setting: str, key: str, s: feed.Setup | None) -> None:
        pins = dict(self.settings.get(setting) or {})
        if s is None:
            pins.pop(key, None)
        else:
            pins[key] = s.runs[0][0].name
        self.settings[setting] = pins
        save_settings(self.settings)
        self.render_rail()
        self.render_main()

    def set_base(self, h: feed.Heading, s: feed.Setup) -> None:
        """Pin a base: it replaces the base of its own kind of run (same length and display)."""
        self.settings["bases"] = feed.pin(self.settings.get("bases"), h, s)
        save_settings(self.settings)
        self.render_rail()
        self.render_main()

    def choose_settings(self, h: feed.Heading, s: feed.Setup | None) -> None:
        self._pin("chosen", h.key, s)

    def _chosen_setup(self, h: feed.Heading) -> feed.Setup | None:
        name = (self.settings.get("chosen") or {}).get(h.key)
        return next((s for s in h.setups if name in {f.name for f in s.folders}), None)

    def open_profile(self, key: str) -> None:
        self.profile_key = key
        self.view_tweaks = False
        self.view_market = False
        self.render_rail()
        self.render_main()

    # --- extensions on a game's page --------------------------------------------------------

    def extensions_for(self, h: feed.Heading) -> list[extension.Installed]:
        """Installed extensions made for this heading's game (manifest "games")."""
        apps = {
            str((r.get("capture") or {}).get("app") or "").casefold()
            for s in h.setups
            for _, r in s.runs
        }
        return [
            inst
            for inst in extension.discover(self.extensions_root)
            if {g.casefold() for g in inst.manifest.games} & apps
        ]

    def ext_running(self) -> bool:
        run = self.ext_run
        return bool(run and run["thread"].is_alive())

    def ext_values(self, ext_id: str) -> dict:
        return dict((self.settings.get("ext_options") or {}).get(ext_id) or {})

    def set_ext_value(self, ext_id: str, arg: str, value) -> None:
        opts = dict(self.settings.get("ext_options") or {})
        opts[ext_id] = {**opts.get(ext_id, {}), arg: value}
        self.settings["ext_options"] = opts
        save_settings(self.settings)
        if self.ext_preview and self.ext_preview["id"] == ext_id:
            if self.ext_preview_job:
                self.root.after_cancel(self.ext_preview_job)
            self.ext_preview_job = self.root.after(EXT_PREVIEW_MS, self.refresh_ext_preview)

    def ext_added(self, ext_id: str) -> dict[str, list[dict]]:
        """The choices the user added to the extension's options with "add", by arg."""
        lib = (self.settings.get("ext_choices") or {}).get(ext_id) or {}
        return {arg: [dict(c) for c in choices] for arg, choices in lib.items()}

    def ext_argv(self, inst: extension.Installed) -> list[str]:
        """The run's arguments from the extension's fields as set."""
        m = inst.manifest
        return extension.argv_for(m.options, self.ext_values(m.id), self.ext_added(m.id))

    def add_ext_choice(self, inst: extension.Installed, o: dict) -> None:
        """Ask for a new choice for an option with "add" (a Workshop map, say), have the
        extension read it, keep it in settings.json and pick it. What's wrong with the text is
        said in the dialog, which asks again with the text kept."""
        m, arg = inst.manifest, o["arg"]
        add = o.get("add") or {}
        title = add.get("title") or add.get("label") or f"Add {o['label'].lower()}"
        prompt = add.get("prompt") or f"A new {o['label'].lower()} for {m.name}."
        text, problem = "", ""
        while True:
            answer = TextDialog.ask(
                self, title, f"{problem}\n\n{prompt}" if problem else prompt, initial=text,
                action="Add",
            )  # fmt: skip
            if answer is None:
                return
            try:
                choice = extension.add_choice(inst, arg, answer)
                break
            except extension.ExtensionError as e:
                text, problem = answer, str(e)
            except Exception as e:  # noqa: BLE001  an extension's bug, said, never a crash
                text, problem = answer, f"{m.name} couldn't read that: {e}"
        lib = dict(self.settings.get("ext_choices") or {})
        mine = dict(lib.get(m.id) or {})
        own = {c.get("value") for c in o["choices"]}
        kept = [c for c in mine.get(arg, []) if c.get("value") != choice["value"]]
        mine[arg] = kept if choice["value"] in own else [*kept, choice]
        lib[m.id] = mine
        self.settings["ext_choices"] = lib
        self.set_ext_value(m.id, arg, choice["value"])  # saves settings.json too
        self.render_main()

    def remove_ext_choice(self, inst: extension.Installed, o: dict, value: str) -> None:
        """Take a choice the user added out of the list; the option goes back to its default
        when it was the one picked."""
        m, arg = inst.manifest, o["arg"]
        lib = dict(self.settings.get("ext_choices") or {})
        mine = dict(lib.get(m.id) or {})
        mine[arg] = [c for c in mine.get(arg, []) if c.get("value") != value]
        lib[m.id] = mine
        self.settings["ext_choices"] = lib
        if self.ext_values(m.id).get(arg, o.get("default")) == value:
            self.set_ext_value(m.id, arg, o.get("default"))
        else:
            save_settings(self.settings)
        self.render_main()

    def ext_preview_lines(self, inst: extension.Installed) -> list[str] | None:
        """The extension's preview of a run with the options as set, or None when it has none.
        An extension that doesn't load shows none (Start says why); a preview that fails says
        so in the box."""
        argv = self.ext_argv(inst)
        try:
            return extension.preview(inst, argv)
        except extension.ExtensionError:
            return None
        except Exception as e:  # noqa: BLE001  an extension's bug, shown, never a crash
            return [f"Preview failed: {e}"]

    def refresh_ext_preview(self) -> None:
        self.ext_preview_job = None
        shown = self.ext_preview
        if not shown or self.closed or not shown["box"].winfo_exists():
            return
        self._fill_preview(shown["box"], self.ext_preview_lines(shown["inst"]) or [])

    def start_extension(self, inst: extension.Installed) -> None:
        """Run an installed extension on a thread with the options its panel shows; its lines
        come back as events, and Stop sets the event its Host checks."""
        m = inst.manifest
        if self.ext_running():
            return
        if self.recorder and self.recorder.state != "idle":
            self.show_note("A capture is recording.", "Stop it before an auto benchmark.", "warn")
            return
        argv = self.ext_argv(inst)
        stopping = threading.Event()
        events = self.events

        def work() -> None:
            try:
                code = extension.run(
                    m.id,
                    argv,
                    say=lambda text: events.put(("ext_line", {"text": str(text)})),
                    root=self.extensions_root,
                    captures_root=self.captures_root,
                    stopping=stopping,
                )
                events.put(("ext_done", {"code": code}))
            except Exception as e:  # noqa: BLE001  shown in the panel, never crash the window
                events.put(("ext_done", {"code": 1, "error": str(e)}))

        thread = threading.Thread(target=work, daemon=True)
        self.ext_run = {
            "id": m.id, "name": m.name, "argv": argv, "lines": [], "state": "running",
            "stopping": stopping, "thread": thread,
        }  # fmt: skip
        thread.start()
        self.render_main()
        self.set_status()

    def stop_extension(self) -> None:
        run = self.ext_run
        if run and run["state"] == "running":
            run["stopping"].set()
            run["state"] = "stopping"
            self._repaint_ext()
            self.set_status()

    def _stop_then_close(self) -> None:
        self.confirm = None
        self.render_setup()
        self.close_after_ext = True
        self.stop_extension()

    def ext_finished(self, code: int, error: str | None = None) -> None:
        run = self.ext_run
        if run is None:
            return
        run["state"] = "done" if code == 0 else "stopped" if code == 130 else "failed"
        if error:
            run["lines"] = [*run["lines"], f"Error: {error}"][-EXT_LINES:]
        self.refresh_history()  # its runs are saved by now
        self.set_status()
        if self.close_after_ext:
            self.on_close()

    def dismiss_extension(self) -> None:
        if not self.ext_running():
            self.ext_run = None
            self.render_main()

    def _repaint_ext(self) -> None:
        if self.profile_key and not self.closed:
            self.render_main()

    def _ext_panel(self, page, inst: extension.Installed) -> None:
        """An installed extension on its game's page: what it does and touches, its options,
        Start; while it runs, its lines and Stop."""
        t = self.t
        m = inst.manifest
        run = self.ext_run if self.ext_run and self.ext_run["id"] == m.id else None
        box = frame(page, t, "surface1", border="border")
        box.pack(fill="x", pady=(0, sp("md")))
        inner = frame(box, t, "surface1")
        inner.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("md")))
        head = frame(inner, t, "surface1")
        head.pack(fill="x", pady=(0, sp("sm")))
        silk(head, t, m.name, bg="surface1").pack(side="left")
        label(head, t, f"v{m.version}", font="mono_xs", fg="text3", bg="surface1").pack(
            side="right"
        )
        RichText(inner, t, m.purpose, bg="surface1").pack(fill="x")
        RichText(
            inner, t, f"Touches: {m.access}.", fg="text3", mono_fg="text3", bg="surface1",
        ).pack(fill="x", pady=(sp("xs"), 0))  # fmt: skip
        if run is None:
            self._ext_options(inner, inst)
            return
        state = run["state"]
        level, word = {
            "running": ("info", "Running"), "stopping": ("warn", "Stopping"),
            "done": ("ok", "Done"), "stopped": ("idle", "Stopped"), "failed": ("error", "Failed"),
        }[state]  # fmt: skip
        now = frame(inner, t, "surface1")
        now.pack(fill="x", pady=(sp("md"), sp("sm")))
        if state == "running":  # the button first: a long argv never pushes it off
            FlatButton(now, t, "Stop", self.stop_extension, "secondary").pack(side="right")
        elif state != "stopping":
            FlatButton(now, t, "Close", self.dismiss_extension, "ghost").pack(side="right")
        Lamp(now, t, level, bg="surface1").pack(side="left", padx=(0, sp("sm")))
        silk(now, t, word, bg="surface1", fg="text1").pack(side="left")
        label(now, t, " ".join(run["argv"]), font="mono_xs", fg="text3", bg="surface1").pack(
            side="left", padx=(sp("md"), 0)
        )
        well = frame(inner, t, "background", border="border")
        well.pack(fill="x")
        lines = run["lines"] or ["Starting…"]
        for text in lines[-EXT_SHOWN:]:
            label(
                well, t, text, font="mono_xs", fg="text2", bg="background", anchor="w",
                justify="left",
            ).pack(fill="x", padx=sp("sm"), pady=(sp("2xs"), 0))  # fmt: skip
        if state in ("done", "stopped", "failed"):
            hint = (
                "Its runs are in the list on the left, under this game."
                if state == "done"
                else "Runs it finished are in the list on the left; the run it was on is gone."
            )
            label(inner, t, hint, font="caption", fg="text3", bg="surface1", anchor="w").pack(
                fill="x", pady=(sp("sm"), 0)
            )

    def _ext_options(self, parent, inst: extension.Installed) -> None:
        """The manifest's options: those without a group in one row, its flags in a grid under
        it, then each group under its heading, as a grid of fields or, when its options name a
        row and a column, a table. An extension with a preview shows it last, redrawn as the
        options change. Start ends the row, or the preview when there is one, so a long list
        never pushes it off."""
        t = self.t
        m = inst.manifest
        values = self.ext_values(m.id)
        busy = self.ext_running() or bool(self.recorder and self.recorder.state != "idle")
        lines = self.ext_preview_lines(inst)
        row = frame(parent, t, "surface1")
        loose = [o for o in m.options if not o.get("group") and o["kind"] != "flag"]
        if loose or lines is None:
            row.pack(fill="x", pady=(sp("md"), 0))
        start = FlatButton(
            row if lines is None else frame(parent, t, "surface1"), t, "Start",
            lambda: self.start_extension(inst), "secondary",
        )  # fmt: skip
        start.set_enabled(not busy)
        if lines is None:
            start.pack(side="right")  # packed first: the fields get what's left of the row
        for o in loose:
            silk(row, t, o["label"], bg="surface1").pack(side="left", padx=(0, sp("sm")))
            self._ext_control(row, inst, o, values).pack(side="left", padx=(0, sp("lg")))
        groups: dict[str | None, list[dict]] = {}
        flags = [o for o in m.options if not o.get("group") and o["kind"] == "flag"]
        if flags:
            groups[None] = flags
        for o in m.options:
            if o.get("group"):
                groups.setdefault(o["group"], []).append(o)
        for group, opts in groups.items():
            if group:
                silk(parent, t, group, bg="surface1").pack(anchor="w", pady=(sp("md"), 0))
            grid = frame(parent, t, "surface1")
            grid.pack(fill="x", pady=(sp("sm") if group else sp("md"), 0))
            if any("row" in o for o in opts):
                self._ext_table(grid, inst, opts, values)
                continue
            cells = []
            for o in opts:
                if o["kind"] == "flag":
                    cells.append(self._ext_control(grid, inst, o, values))
                    continue
                cell = frame(grid, t, "surface1")
                silk(cell, t, o["label"], bg="surface1").pack(side="left", padx=(0, sp("sm")))
                self._ext_control(cell, inst, o, values).pack(side="left")
                cells.append(cell)
            flow(grid, cells, sp("lg"), sp("xs"))
        if lines is None:
            self.ext_preview = None
            return
        foot = start.master
        foot.pack(fill="x", pady=(sp("md"), 0))
        start.pack(side="right", anchor="n")
        box = frame(foot, t, "background", border="border")
        box.pack(side="left", fill="x", expand=True, padx=(0, sp("md")))
        self.ext_preview = {"id": m.id, "inst": inst, "box": box}
        self._fill_preview(box, lines)

    def _fill_preview(self, box, lines: list[str]) -> None:
        """An extension's preview lines in their box, wrapped to its width."""
        t = self.t
        for w in box.winfo_children():
            w.destroy()
        width = box.winfo_width()
        lines = lines or ["…"]
        for i, text in enumerate(lines):
            lab = label(
                box, t, text, font="mono_xs", fg="text2", bg="background", anchor="w",
                justify="left",
            )  # fmt: skip
            if width > 1:
                lab.configure(wraplength=max(width - 2 * sp("sm"), 100))
            last = sp("xs") if i == len(lines) - 1 else 0
            lab.pack(fill="x", padx=sp("sm"), pady=(sp("2xs"), last))
        if not box.bind("<Configure>"):
            box.bind("<Configure>", lambda e: [
                w.configure(wraplength=max(e.width - 2 * sp("sm"), 100))
                for w in box.winfo_children()
            ])  # fmt: skip

    def _ext_table(self, grid, inst: extension.Installed, opts: list[dict], values: dict) -> None:
        """A group whose options name a row and a column: a row heading for each row (a
        setting), a column heading for each column (its baseline, its test values), each
        option's field in its cell."""
        t = self.t
        rows = list(dict.fromkeys(o["row"] for o in opts))
        cols = list(dict.fromkeys(o["column"] for o in opts))
        for j, name in enumerate(cols):
            label(grid, t, name, font="caption", fg="text3", bg="surface1", anchor="w").grid(
                row=0, column=j + 1, sticky="w", padx=(0, sp("lg")), pady=(0, sp("xs"))
            )
        for i, name in enumerate(rows):
            label(grid, t, name, fg="text2", bg="surface1", anchor="w").grid(
                row=i + 1, column=0, sticky="w", padx=(0, sp("lg")), pady=(0, sp("xs"))
            )
        for o in opts:  # each field as wide as its column's widest, so the columns line up
            i, j = rows.index(o["row"]), cols.index(o["column"])
            self._ext_control(grid, inst, o, values, table=True).grid(
                row=i + 1, column=j + 1, sticky="ew", padx=(0, sp("lg")), pady=(0, sp("xs"))
            )

    def _ext_control(
        self, holder, inst: extension.Installed, o: dict, values: dict, table: bool = False
    ):
        """One option's field: a number box, a segmented control (a few choices, outside a
        table) or a list, a list of checkable values (multi), a text box or a checkbox."""
        t = self.t
        ext_id = inst.manifest.id
        arg, kind = o["arg"], o["kind"]
        current = values.get(arg, o.get("default"))

        def save(value) -> None:
            self.set_ext_value(ext_id, arg, value)

        if kind == "flag":
            var = tk.BooleanVar(value=bool(current))
            text = o["label"] if table else o.get("help") or o["label"]
            return Check(holder, t, text, var, lambda: save(var.get()), bg="surface1")
        if kind == "multi":
            return self._ext_multi(holder, o, current, save)
        if kind == "choice":
            added = self.ext_added(ext_id).get(arg, []) if o.get("add") is not None else []
            choices = [(c["label"], "" if c.get("value") is None else c["value"])
                       for c in [*o["choices"], *added]]  # fmt: skip
            now = "" if current is None else str(current)
            if o.get("add") is not None:
                return self._ext_library(holder, inst, o, choices, now, added)
            if not table and len(choices) <= 3:
                var = tk.StringVar(value=now)
                return Segmented(holder, t, choices, var, lambda: save(var.get() or None))
            words = [w for w, _ in choices]
            var = tk.StringVar(value=next((w for w, v in choices if v == now), words[0]))
            box = ttk.Combobox(
                holder, textvariable=var, values=words, state="readonly",
                font=t.fonts["body_sm"], width=max(len(w) for w in words) + 1,
            )  # fmt: skip
            box.bind(
                "<<ComboboxSelected>>",
                lambda _e: save(dict(choices).get(var.get()) or None),
            )
            return self._wheel_scrolls_page(box)
        if kind == "int":
            var = tk.StringVar(value="" if current is None else str(current))
            lo, hi = o.get("min", 1), o.get("max", 50)
            picks = [n for n in (1, 2, 3, 5, 8, 10, 15, 20, 30) if lo <= n <= hi]
            box = ttk.Combobox(
                holder, textvariable=var, values=[str(n) for n in picks], width=4,
                font=t.fonts["mono_sm"],
            )  # fmt: skip
            var.trace_add("write", lambda *_a: save(var.get()))
            return self._wheel_scrolls_page(box)
        var = tk.StringVar(value=str(current or ""))  # text
        entry = ttk.Entry(holder, textvariable=var, width=18, font=t.fonts["body_sm"])
        var.trace_add("write", lambda *_a: save(var.get()))
        return entry

    def _ext_library(self, holder, inst: extension.Installed, o: dict, choices, now, added):
        """A choice the user adds to: its list (the manifest's choices, then the user's), an Add
        button, and Remove while one of the user's own is picked."""
        t = self.t
        ext_id, arg = inst.manifest.id, o["arg"]
        known = [v for _, v in choices]
        if now not in known:  # removed since, or never set: the default
            d = o.get("default")
            now = "" if d is None else str(d)
        cell = frame(holder, t, "surface1")
        words = [w for w, _ in choices]
        var = tk.StringVar(value=next((w for w, v in choices if v == now), words[0]))

        def picked(_e=None) -> None:
            self.set_ext_value(ext_id, arg, dict(choices).get(var.get()) or None)
            self.root.after_idle(self.render_main)  # Remove shows for the user's own only

        box = ttk.Combobox(
            cell, textvariable=var, values=words, state="readonly", font=t.fonts["body_sm"],
            width=max(len(w) for w in words) + 1,
        )  # fmt: skip
        box.bind("<<ComboboxSelected>>", picked)
        self._wheel_scrolls_page(box).pack(side="left")
        add = o.get("add") or {}
        FlatButton(
            cell, t, add.get("label") or "Add", lambda: self.add_ext_choice(inst, o), "ghost",
            small=True,
        ).pack(side="left", padx=(sp("sm"), 0))  # fmt: skip
        if any(c.get("value") == now for c in added):
            FlatButton(
                cell, t, "Remove", lambda: self.remove_ext_choice(inst, o, now), "ghost",
                small=True,
            ).pack(side="left", padx=(sp("xs"), 0))  # fmt: skip
        return cell

    def _wheel_scrolls_page(self, box: ttk.Combobox) -> ttk.Combobox:
        """The wheel over a list field scrolls the page: Tk's own binding would change the
        field's value as the pointer passes over it."""
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            box.bind(seq, lambda e: (self.page_profile.scroll(wheel_steps(e)), "break")[1])
        return box

    def _ext_multi(self, holder, o: dict, current, save):
        """A multi option: a list field whose menu ticks any number of its values; it opens
        again after each tick, so several are picked in one go (a click outside closes it)."""
        t = self.t
        choices = [(c["label"], c["value"]) for c in o["choices"]]
        picked = set(current) if isinstance(current, (list, tuple)) else set()
        ticks = {v: tk.BooleanVar(value=v in picked) for _, v in choices}

        def words() -> str:
            return ", ".join(w for w, v in choices if ticks[v].get()) or "–"

        var = tk.StringVar(value=words())
        box = ttk.Combobox(
            holder, textvariable=var, values=[], state="readonly", font=t.fonts["body_sm"],
            width=max(len(w) for w, _ in choices) + 6,
        )  # fmt: skip
        menu = self._menu(box)
        box.menu = menu  # for tests
        opened = {"by_user": False}

        def open_(_e=None) -> str:
            opened["by_user"] = True
            menu.tk_popup(box.winfo_rootx(), box.winfo_rooty() + box.winfo_height())
            return "break"

        def tick() -> None:
            save([v for _, v in choices if ticks[v].get()])
            var.set(words())
            # open it again only after a tick in the menu the user opened: on Windows posting a
            # menu waits until it closes, so a tick from code (a test) must never post it
            if opened["by_user"] and box.winfo_ismapped():
                opened["by_user"] = False
                box.after_idle(open_)

        for w, v in choices:
            menu.add_checkbutton(label=w, variable=ticks[v], command=tick, selectcolor=t.c["text1"])
        for seq in ("<Button-1>", "<space>", "<Return>", "<Down>"):
            box.bind(seq, open_)
        return box

    # --- the Market ---------------------------------------------------------------------------

    def open_market(self) -> None:
        self.view_market = True
        self.view_tweaks = False
        self.profile_key = None
        self.render_rail()
        self.render_main()
        if self.market_items is None and not self.market_busy:
            self.refresh_market()

    def _market_work(self, busy: str, work, done_kind: str) -> None:
        """Run work() on a worker; its result comes back as done_kind, a failure as
        market_error, so the window never waits on GitHub."""
        if self.market_busy:
            return
        self.market_busy = busy
        self.market_error = None
        events = self.events

        def run() -> None:
            try:
                events.put((done_kind, {"value": work()}))
            except (market.MarketError, extension.ExtensionError, OSError) as e:
                events.put(("market_error", {"message": str(e)}))

        threading.Thread(target=run, daemon=True).start()
        self._repaint_market()

    def refresh_market(self) -> None:
        self._market_work("Reading the Market's list…", market.fetch_index, "market_index")

    def market_install(self, item: market.Listing) -> None:
        root = self.extensions_root
        self._market_work(
            f"Downloading {item.name} {item.version} from GitHub and checking it…",
            lambda: market.install_listing(item, root=root),
            "market_installed",
        )

    def market_check_custom(self) -> None:
        text = self.market_url_var.get().strip()
        if not text:
            return
        if self.market_custom:
            self.market_custom.discard()
            self.market_custom = None
        self._market_work(
            f"Downloading {text} to read what it says it does…",
            lambda: market.fetch_custom(text),
            "market_custom",
        )

    def market_install_custom(self) -> None:
        c = self.market_custom
        if c is None:
            return
        self.market_custom = None
        try:
            m = c.install(self.extensions_root)
        except (extension.ExtensionError, OSError) as e:
            self.market_error = str(e)
        else:
            self.market_url_var.set("")
            self.show_note(f"Installed {m.name} {m.version}.", "not reviewed")
        self._repaint_market()

    def market_cancel_custom(self) -> None:
        if self.market_custom:
            self.market_custom.discard()
            self.market_custom = None
        self._repaint_market()

    def ask_remove_extension(self, inst: extension.Installed) -> None:
        m = inst.manifest
        text = (
            f"Remove {m.name}? Frametrace puts back any file it left changed, then deletes it "
            "and its data. Your captures stay."
        )
        self.confirm = (
            text,
            [
                ("Remove", lambda: self.remove_extension(m.id)),
                ("Cancel", self.cancel_confirm),
            ],
        )
        self.render_setup()

    def remove_extension(self, ext_id: str) -> None:
        self.confirm = None
        self.render_setup()
        try:
            restored = extension.remove(ext_id, self.extensions_root)
        except (extension.ExtensionError, OSError) as e:
            self.market_error = str(e)
        else:
            back = f"Put back {len(restored)} file(s)." if restored else ""
            self.show_note("Extension removed.", back)
        self._repaint_market()

    def market_event(self, kind: str, p: dict) -> None:
        self.market_busy = None
        if kind == "market_index":
            self.market_items = p["value"]
        elif kind == "market_installed":
            m = p["value"]
            self.show_note(f"Installed {m.name} {m.version}.", "checked")
        elif kind == "market_custom":
            self.market_custom = p["value"]
        else:
            self.market_error = p["message"]
        self._repaint_market()

    def _repaint_market(self) -> None:
        if self.view_market and not self.closed:
            self.render_main()

    def render_market(self) -> None:
        """The Market page in the main column: no tabs, one page."""
        installed = market.installed_by_id(self.extensions_root)
        items = self.market_items
        n = "…" if items is None else str(len(items))
        sub = f"Extensions for Frametrace · {n} official · {len(installed)} installed"
        self._header("MK", "Market", sub, [])
        self.tabs.pack_forget()
        for page in (
            self.page_summary, self.page_text, self.page_game, self.page_system,
            self.page_compare, self.page_profile, self.page_tweaks,
        ):  # fmt: skip
            page.pack_forget()
        self.fill_market(items, installed)
        self.page_market.pack(fill="both", expand=True)
        self.shown = "Market"
        lines = ["Frametrace Market"]
        for item in items or []:
            lines.append(f"{item.name} {item.version} ({item.repo}): {item.purpose}")
        self.shown_text = "\n".join(lines)
        self.copy_btn.set_text("Copy list")
        self.copy_btn.set_enabled(bool(items))
        self.folder_btn.set_enabled(True)
        self.compare_btn.set_enabled(False)

    def fill_market(self, items, installed: dict) -> None:
        t = self.t
        page = self.page_market.inner
        for child in page.winfo_children():
            child.destroy()
        intro = frame(page, t, "surface1", border="border")
        intro.pack(fill="x", pady=(0, sp("md")))
        inner = frame(intro, t, "surface1")
        inner.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("md")))
        silk(inner, t, "Extensions", bg="surface1").pack(anchor="w", pady=(0, sp("sm")))
        RichText(
            inner, t,
            "An extension runs Frametrace for one purpose, such as benchmarking a game's map "
            "again and again. It shows on its game's page in the list on the left. Official "
            "ones are reviewed, and each download is checked against the Market's list before "
            "it installs. Each one says what it touches.",
            bg="surface1",
        ).pack(fill="x")  # fmt: skip
        if self.market_busy or self.market_error:
            row = frame(inner, t, "surface1")
            row.pack(fill="x", pady=(sp("md"), 0))
            level = "info" if self.market_busy else "error"
            Lamp(row, t, level, bg="surface1").pack(side="left", padx=(0, sp("sm")))
            text = self.market_busy or self.market_error or ""
            RichText(row, t, text, bg="surface1").pack(side="left", fill="x", expand=True)
            if self.market_error:
                FlatButton(row, t, "Try again", self.refresh_market, "ghost", small=True).pack(
                    side="right"
                )
        running = self.ext_run["id"] if self.ext_running() and self.ext_run else None
        listed = set()
        silk(page, t, "Official").pack(anchor="w", pady=(sp("sm"), sp("sm")))
        if items is None:
            label(page, t, "Reading the list…", fg="text3").pack(anchor="w")
        elif not items:
            label(page, t, "No official extensions yet.", fg="text3").pack(anchor="w")
        for item in items or []:
            listed.add(item.id)
            self._market_card(page, item, installed.get(item.id), market.state(item, installed),
                              running)  # fmt: skip
        others = [i for k, i in installed.items() if k not in listed]
        if others:
            silk(page, t, "Installed from elsewhere").pack(anchor="w", pady=(sp("md"), sp("sm")))
            for inst in others:
                self._market_card(page, None, inst, "custom", running)
        self._custom_panel(page)

    def _market_card(self, page, item, inst, state: str, running: str | None) -> None:
        """One extension: name, version, games, purpose, what it touches, its state and the
        button for it."""
        t = self.t
        m = inst.manifest if inst else None
        name = item.name if item else m.name
        version = item.version if item else m.version
        games = item.games if item else m.games
        purpose = item.purpose if item else m.purpose
        access = item.access if item else m.access
        ext_id = item.id if item else m.id
        box = frame(page, t, "surface1", border="border")
        box.pack(fill="x", pady=(0, sp("sm")))
        inner = frame(box, t, "surface1")
        inner.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("md")))
        head = frame(inner, t, "surface1")
        head.pack(fill="x")
        label(head, t, name, font="subheading", bg="surface1").pack(side="left")
        label(head, t, f"  v{version}", font="mono_sm", fg="text3", bg="surface1").pack(
            side="left", anchor="s"
        )
        label(
            head, t, ", ".join(games) or "any game", font="mono_xs", fg="text3", bg="surface1"
        ).pack(side="right")
        RichText(inner, t, purpose, bg="surface1").pack(fill="x", pady=(sp("xs"), 0))
        RichText(inner, t, f"Touches: {access}.", fg="text3", mono_fg="text3",
                 bg="surface1").pack(fill="x", pady=(sp("xs"), 0))  # fmt: skip
        row = frame(inner, t, "surface1")
        row.pack(fill="x", pady=(sp("sm"), 0))
        level, word = {
            "install": ("idle", "Not installed"),
            "installed": ("ok", "Installed"),
            "update": ("warn", f"Update: v{m.version if m else '?'} installed"),
            "changed": ("warn", "Not the reviewed copy"),
            "custom": ("warn", "Not reviewed"),
        }[state]
        Lamp(row, t, level, bg="surface1").pack(side="left", padx=(0, sp("sm")))
        silk(row, t, word, bg="surface1", fg="text1").pack(side="left")
        busy = bool(self.market_busy) or running == ext_id
        if state in ("install", "update", "changed") and item is not None:
            word = {"install": "Install", "update": "Update", "changed": "Reinstall"}[state]
            b = FlatButton(row, t, word, lambda i=item: self.market_install(i), "secondary")
            b.pack(side="right")
            b.set_enabled(not busy)
        if inst is not None:
            r = FlatButton(row, t, "Remove", lambda i=inst: self.ask_remove_extension(i), "ghost")
            r.pack(side="right", padx=(0, sp("sm")))
            r.set_enabled(not busy)
        if running == ext_id:
            label(row, t, "running now", font="caption", fg="text3", bg="surface1").pack(
                side="right", padx=(0, sp("sm"))
            )

    def _custom_panel(self, page) -> None:
        """Add custom extension: a GitHub address, Check, then what it says it touches and that
        nobody reviewed it, and Install anyway."""
        t = self.t
        silk(page, t, "Add custom extension").pack(anchor="w", pady=(sp("md"), sp("sm")))
        box = frame(page, t, "surface1", border="border")
        box.pack(fill="x", pady=(0, sp("md")))
        inner = frame(box, t, "surface1")
        inner.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("md")))
        RichText(
            inner, t,
            "Any GitHub repo with a frametrace-extension.json. Frametrace downloads it and shows "
            "what it says it touches before anything is installed.",
            fg="text2", bg="surface1",
        ).pack(fill="x")  # fmt: skip
        row = frame(inner, t, "surface1")
        row.pack(fill="x", pady=(sp("sm"), 0))
        entry = ttk.Entry(row, textvariable=self.market_url_var, font=t.fonts["mono_sm"])
        entry.pack(side="left", fill="x", expand=True, padx=(0, sp("sm")))
        entry.bind("<Return>", lambda _e: self.market_check_custom())
        check = FlatButton(row, t, "Check", self.market_check_custom, "secondary")
        check.pack(side="right")
        check.set_enabled(not self.market_busy)
        c = self.market_custom
        if c is None:
            return
        m = c.manifest
        warn = frame(inner, t, "surface2", border="border_visible")
        warn.pack(fill="x", pady=(sp("md"), 0))
        w = frame(warn, t, "surface2")
        w.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("md")))
        head = frame(w, t, "surface2")
        head.pack(fill="x")
        label(head, t, m.name, font="subheading", bg="surface2").pack(side="left")
        label(head, t, f"  v{m.version}", font="mono_sm", fg="text3", bg="surface2").pack(
            side="left", anchor="s"
        )
        label(head, t, f"{c.repo} @ {c.ref}", font="mono_xs", fg="text3", bg="surface2").pack(
            side="right"
        )
        RichText(w, t, m.purpose, bg="surface2").pack(fill="x", pady=(sp("xs"), 0))
        RichText(w, t, f"Says it touches: {m.access}.", bg="surface2").pack(
            fill="x", pady=(sp("xs"), 0)
        )
        lamp = frame(w, t, "surface2")
        lamp.pack(fill="x", pady=(sp("sm"), 0))
        Lamp(lamp, t, "warn", bg="surface2").pack(
            side="left", anchor="n", padx=(0, sp("sm")), pady=(mid(t, "body_sm", px(8)), 0)
        )
        RichText(
            lamp, t,
            "Nobody has reviewed this extension. It runs with your Windows account's rights "
            "when you start it: install it only if you trust whoever wrote it.",
            bg="surface2",
        ).pack(side="left", fill="x", expand=True)  # fmt: skip
        btns = frame(w, t, "surface2")
        btns.pack(fill="x", pady=(sp("sm"), 0))
        FlatButton(btns, t, "Install anyway", self.market_install_custom, "secondary").pack(
            side="right"
        )
        FlatButton(btns, t, "Cancel", self.market_cancel_custom, "ghost").pack(
            side="right", padx=(0, sp("sm"))
        )

    # --- organizing captures -------------------------------------------------------------------

    def custom_groups(self) -> list[str]:
        """Groups the user made, newest first."""
        seen: list[str] = []
        for _, r in self.captures:
            g = summary.group(r)
            if g and g not in seen:
                seen.append(g)
        return seen

    def _group_of(self, folder: Path) -> str | None:
        try:
            return summary.group(self.result_for(folder))
        except StopIteration:
            return None

    def _save_user(self, folders: list[Path], **fields) -> None:
        """Write label/group/bundle/benchmark/baseline into each capture and refresh the list
        and views."""
        self._write_user([(folders, fields)])

    def rename_capture(self, key: Path) -> None:
        s = self.setup_for(key)
        if s is not None and s.parent is not None:
            s = s.parent  # a run inside a bundle: the bundle carries the name
        try:
            result = s.result if s else self.result_for(key)
        except StopIteration:
            return
        folders = s.folders if s else [key]
        what = f"these {len(folders)} runs" if len(folders) > 1 else "this row"
        text = TextDialog.ask(
            self,
            "Rename",
            f"A name for {what}, like the settings you changed. It shows in the list, the"
            " report and comparisons. Leave it empty to name it after what changed.",
            (s.label if s else summary.label(result)) or "",
        )
        if text is not None:
            self._save_user(folders, label=text)

    def ask_group(self, folders: list[Path], current: str | None = None) -> None:
        text = TextDialog.ask(
            self,
            "Rename group" if current else "New group",
            f"A name for the group of {len(folders)} capture{'s' if len(folders) > 1 else ''},"
            " like a test session or the setting you're tuning.",
            current or "",
            choices=[g for g in self.custom_groups() if g != current],
        )
        if text:
            if current:  # keep a renamed group folded or open as it was
                folded = [text if g == current else g for g in self.settings.get("collapsed", [])]
                self.settings["collapsed"] = folded
                save_settings(self.settings)
            self.move_to_group(folders, text)

    def move_to_group(self, folders: list[Path], group: str | None) -> None:
        self._save_user(folders, group=group)

    def ask_delete(self, folders: Path | list[Path], heading: str | None = None) -> None:
        """Ask in the banner before deleting; the captures go to the Recycle Bin."""
        folders = [folders] if isinstance(folders, Path) else list(folders)
        if not folders:
            return
        setup = self.setup_for(folders[0])
        setup = (setup.parent or setup) if setup else None
        if heading:
            what = f"all {len(folders)} captures in {heading}"
        elif len(folders) == 1:
            r = self.result_for(folders[0])
            what = f"{summary.title(r)} from {summary.when(r['capture'].get('started'))}"
        elif setup and set(folders) == set(setup.folders):
            what = f"{setup.name} ({len(folders)} runs)"
        else:
            what = f"these {len(folders)} captures"
        many = len(folders) > 1
        if os.name == "nt":
            where = f"The folder{'s go' if many else ' goes'} to the Recycle Bin."
        else:
            where = f"The folder{'s are' if many else ' is'} deleted for good."
        self.confirm = (
            f"Delete {what}? {where}",
            [("Delete", lambda: self.delete_captures(folders)), ("Cancel", self.cancel_confirm)],
        )
        self.render_setup()

    def cancel_confirm(self) -> None:
        self.confirm = None
        self.render_setup()

    def delete_captures(self, folders: list[Path]) -> None:
        self.confirm = None
        root = self.captures_root or capture.DEFAULT_ROOT
        for keep, fields in self._repoint(set(folders)):  # a baseline named after a run that goes
            for folder in keep:
                try:
                    capture.save_user(folder, **fields)
                except (OSError, ValueError):
                    pass
        done, failed = 0, 0
        for folder in folders:
            try:
                capture.delete_capture(folder, root)
                done += 1
            except (OSError, capture.CaptureError):
                failed += 1
            self.traces.pop(folder, None)
        self.selected = [f for f in self.selected if f not in folders]
        self.render_setup()
        self.refresh_history()
        note = f"Deleted {done} capture{'s' if done != 1 else ''}."
        self.show_note(
            note + (f" {failed} couldn't be deleted." if failed else ""), "",
            level="warn" if failed else "ok",
        )  # fmt: skip

    def _compare_with(self, folder: Path) -> None:
        other = [f for f in self.selected if f != folder]
        if other:
            self.selected = [other[-1], folder]
            self.render_rail()
            self.render_main()
            self.tabs.select("Compare")

    def _copy_report_of(self, folder: Path, single: bool = False) -> None:
        try:
            r = self.result_for(folder) if single else self.view_for(folder)
            text = report.render(r, self.goal_key(), self.target_fps())
        except StopIteration:
            return
        self._to_clipboard(text)
        self.show_note("Report copied to the clipboard.", f"{len(text):,} chars")

    def _render_foot(self) -> None:
        t = self.t
        for child in self.foot.winfo_children():
            child.destroy()
        rows = [self.pm_status, self.trace_status]
        if self.sharer.available:
            rows.append(self.share_status)
        for level, name, value in rows:
            r = frame(self.foot, t)
            r.pack(fill="x", pady=sp("2xs"))
            Lamp(r, t, level).pack(side="left", padx=(0, sp("sm")))
            label(r, t, name, font="caption", fg="text2").pack(side="left")
            label(r, t, value, font="mono_xs", fg="text3").pack(side="right")
        if self.sharer.available:
            self._contributor_row()
        if self.sharer.available and self.sharer.has_shared:
            FlatButton(
                self.foot, t, "Delete my shared data", self.ask_forget, "ghost", small=True
            ).pack(anchor="w", pady=(sp("sm"), 0))

    def _contributor_row(self) -> None:
        """Under Sharing, with sharing on or off: the ID this install's data is filed under in
        the public dataset, so anyone can look at what they shared, or see that nothing is
        there. A link: it copies the ID and opens its page (open_contributor)."""
        t = self.t
        row = tk.Frame(
            self.foot, bg=t.c["background"], cursor="hand2", takefocus=1, highlightthickness=1,
            highlightbackground=t.c["background"], highlightcolor=t.c["accent"],
        )  # fmt: skip
        row.pack(fill="x", pady=sp("2xs"))
        # line the words up with the status names above (lamp and its gap; the ring's 1 px)
        indent = tk.Frame(row, bg=t.c["background"], width=px(8) + sp("sm") - 1, height=1)
        indent.pack(side="left")
        name = label(row, t, "Contributor ID", font="caption", fg="text2")
        name.pack(side="left")
        key = label(row, t, self.sharer.contributor, font="mono_xs", fg="text3")
        key.pack(side="right")

        def paint(hover: bool) -> None:
            key.configure(fg=t.c["text1" if hover else "text3"])

        for w in (row, indent, name, key):
            w.bind("<Enter>", lambda _e: paint(True), add="+")
            w.bind("<Leave>", lambda _e: paint(False), add="+")
            w.bind("<Button-1>", lambda _e: self.open_contributor(), add="+")
        row.bind("<Return>", lambda _e: self.open_contributor())
        row.bind("<space>", lambda _e: self.open_contributor())

    def open_contributor(self) -> None:
        """Copy the contributor ID and open its page in the dataset; with nothing shared under
        it, the list of every contributor instead, where it isn't."""
        import webbrowser

        key = self.sharer.contributor
        self._to_clipboard(key)
        if self.sharer.total:
            webbrowser.open(share.contributor_url(key))
            self.show_note(
                "Your page in the dataset is open; it updates once a day. ID copied.", key
            )
        else:
            webbrowser.open(share.CONTRIBUTORS_URL)
            self.show_note("Nothing is shared under this ID. ID copied.", key, level="info")

    def system_line(self) -> str:
        info = self.system
        if not info:
            return "Reading system info..."
        parts = [
            info.cpu
            and info.cpu.replace("AMD ", "").replace(" Processor", "").replace("-Core", "C")
        ]
        gpu = info.main_gpu
        if gpu:
            parts.append(gpu.name.replace("NVIDIA GeForce ", "").replace("AMD Radeon ", "Radeon "))
        if info.ram_total_gb:
            parts.append(
                f"{info.ram_total_gb:.0f} GB {info.ram_type or ''} @ {info.ram_running_mts or '?'}"
            )
        disp = info.main_display
        if disp:
            parts.append(f"{disp.width}x{disp.height} @ {disp.refresh_hz} Hz")
        # one fact per line, like a spec plate: CPU, GPU, RAM, display
        return "\n".join(p for p in parts if p)

    def render_setup(self) -> None:
        t = self.t
        for child in self.banner.winfo_children():
            child.destroy()
        issue = (
            ("warn", self.confirm[0], self.confirm[1])
            if self.confirm
            else self.setup_issue
            or (
                ("error", self.capture_error, [("Dismiss", self.dismiss_error)])
                if self.capture_error
                else self.consent_issue()
            )
        )
        if not issue:
            self.banner.pack_forget()
            return
        level, text, buttons = issue
        bgkey = {"error": "error_bg", "warn": "warning_bg"}.get(level, "surface1")
        fgkey = {"error": "error", "warn": "warning"}.get(level, "text3")
        box = tk.Frame(
            self.banner,
            bg=t.c[bgkey],
            highlightthickness=1,
            highlightbackground=theme.mix(t.c[fgkey], t.c[bgkey], 0.4),
        )
        box.pack(fill="x")
        Lamp(box, t, level).pack(
            side="left",
            anchor="n",
            padx=(sp("md"), sp("sm_plus")),
            pady=(sp("sm_plus") + mid(t, "body_sm", px(8)), 0),
        )
        msg = RichText(box, t, text, font="body_sm", mono="mono_sm", fg="text1", bg=bgkey)
        for name, cmd in reversed(buttons):
            FlatButton(box, t, name, cmd, "secondary", small=True).pack(
                side="right", padx=(0, sp("md")), pady=sp("sm")
            )  # 16 px from the edge, as the lamp is from the left (the banner's 12 x 16 padding)
        msg.pack(side="left", fill="x", expand=True, pady=sp("sm_plus"), padx=(0, sp("sm_plus")))
        self.banner.pack(fill="x", padx=sp("lg"), pady=(sp("md"), 0), before=self.header)

    def dismiss_error(self) -> None:
        self.capture_error = None
        self.render_setup()

    def render_main(self) -> None:
        """Header, summary and tabs for the selected capture (or the empty/recording view)."""
        for child in self.header.winfo_children():
            child.destroy()
        result = self.current_result()
        state = self.recorder.state if self.recorder else "idle"
        busy = state in ("recording", "stopping", "analyzing")
        if busy:
            self._header(
                "REC",
                "Recording" if state == "recording" else "Analyzing",
                self.record_info.get("sub", ""),
                [],
            )
        elif self.view_market:
            self.render_market()
            return
        elif self.view_tweaks:
            self.render_tweaks()
            return
        elif self.layer_for(self.profile_key):
            self.render_layer()
            return
        elif self.profile_key and self.heading_for(self.profile_key):
            self.render_profile()
            return
        elif result:
            s = self.setup_for(self.selected[-1])
            sub = summary.subtitle(result)
            if s and s.parent is not None:  # a run inside a bundle
                i = s.parent.children.index(s) + 1
                out = ", left out of the bundle" if s.status == "out" else ""
                sub = f"Run {i} of {s.parent.count}{out} · {sub}"
                s = s.parent
            title = s.name if s and s.kind in feed.NAMED else summary.title(result)
            tag = summary.benchmark(result)
            if tag and tag != title:  # the scene, unless the title already says it
                sub = f"{tag} · {sub}"
            self._header(
                summary.initials(summary.name(result)),
                title,
                sub,
                summary.tags(result),
            )
        else:
            where = self.captures_root or capture.DEFAULT_ROOT
            self._header("--", "Ready when you are", f"Captures are saved to {where}", [])
        if not self.tabs.winfo_manager():
            self.tabs.pack(fill="x", padx=(sp("lg"), sp("lg")), after=self.header)
        self.page_profile.pack_forget()
        self.page_tweaks.pack_forget()
        self.page_market.pack_forget()
        two = len(self.selected) == 2
        pair = bool(self.compare_keys())  # two rows, or one row and its baseline
        self.tabs.set_disabled("Compare", not pair)
        self.tabs.set_disabled("Report", not result)
        self.tabs.set_disabled("System", not result)
        self.tabs.set_disabled("Game", not result)
        if not self.captures:
            hint = ""
        elif len(self.selected) > 2:  # counts and keys in Plex Mono (design audit S2-05)
            hint = f"`{len(self.selected)}` selected · `Ctrl+G` group · `Del` · `Esc`"
        elif two:
            hint = "`Ctrl`+click a selected capture to leave the comparison"
        elif pair:
            hint = "Compare: against its baseline"
        else:
            hint = "`Ctrl`+click a second capture to compare"
        self.tab_hint.set(hint)
        self._fit_hint()
        self.folder_btn.set_enabled(True)
        self.copy_btn.set_enabled(bool(result))
        if self.tabs.current not in ("Summary",) and (
            not result or (self.tabs.current == "Compare" and not pair)
        ):
            self.tabs.select("Summary", notify=False)
        self.fill_summary(result, state if busy else None)
        self.show_tab(self.tabs.current)

    def _header(self, initials: str, title: str, sub: str, tags: list[str]) -> None:
        t = self.t
        av = frame(self.header, t, "surface2", border="border", width=px(36), height=px(36))
        av.pack_propagate(False)
        av.pack(side="left", padx=(0, sp("sm_plus")))
        label(av, t, initials, font="mono_sm", fg="text2", bg="surface2").pack(expand=True)
        # the title wraps to two lines before it's cut, the subtitle ends in an ellipsis, and
        # the tags move under the title when they'd crowd it (design audit S4-04)
        tagrow = frame(self.header, t)
        for i, tag in enumerate(tags):
            label(
                tagrow, t, tag, font="mono_xs", fg="text2", bg="surface2", padx=sp("sm"),
                pady=(px(20) - t.fonts["mono_xs"].metrics("linespace")) // 2,
            ).pack(side="left", padx=(sp("sm") if i else 0, 0))  # fmt: skip
        mid = frame(self.header, t)
        mid.pack(side="left", fill="x", expand=True)
        tl = label(mid, t, title, font="subheading", anchor="w", justify="left")
        tl.pack(fill="x")
        sl = label(mid, t, sub, font="mono_xs", fg="text3", anchor="w")
        sl.pack(fill="x", pady=(sp("2xs"), 0))
        self.header_title, self.header_sub = tl, sl
        # the tags' width from the font: new labels have no size until the next layout pass
        xs = t.fonts["mono_xs"]
        tags_w = sum(xs.measure(tag) + 2 * sp("sm") + sp("sm") for tag in tags)
        self._header_parts = (title, sub, tl, sl, tagrow, mid, tags_w)
        self._header_state = None
        self._fit_header()
        self.root.after_idle(self._fit_header)

    def _fit_header(self) -> None:
        parts = getattr(self, "_header_parts", None)
        if not parts:
            return
        title, sub, tl, sl, tagrow, mid, tags_w = parts
        try:
            width = self.header.winfo_width()
            if width <= 1:
                width = self.header.winfo_reqwidth()
        except tk.TclError:
            return
        f = self.t.fonts
        room = max(px(120), width - px(36) - sp("sm_plus"))
        beside = room - tags_w
        on_line = not tags_w or (
            f["subheading"].measure(title) <= beside and f["mono_xs"].measure(sub) <= beside
        )
        avail = beside if on_line else room
        state = (on_line, avail)
        if state == self._header_state:
            return
        self._header_state = state
        try:
            tagrow.pack_forget()
            if tags_w and on_line:
                tagrow.pack(in_=self.header, side="right", padx=(sp("sm"), 0), before=mid)
            elif tags_w:
                tagrow.pack(in_=mid, anchor="w", pady=(sp("xs"), 0))
                tagrow.lift(mid)  # made before mid, it would draw under mid's ground
            two = int(avail * 1.8)  # two lines, give or take a word's wrap
            tl.configure(text=self._fit(title, "subheading", two), wraplength=avail)
            sl.configure(text=self._fit(sub, "mono_xs", avail))
        except tk.TclError:
            pass

    def _set_verdict(self, head: str, sentence: str) -> None:
        self.headline = summary.plain(head)
        for child in self.verdict_head.winfo_children():
            child.destroy()
        self._rich(self.verdict_head, head, "heading", "readout", "text1", "text1").pack(anchor="w")
        self.verdict_text.set(sentence)

    def _show_split(self, recording: bool) -> None:
        if recording:
            self.split_box.pack_forget()
        else:
            self.split_box.pack(fill="x", padx=sp("md"), pady=(0, sp("md")))

    def fill_summary(self, result: dict | None, busy: str | None) -> None:
        t = self.t
        self.split_legend.unbind("<Configure>")
        for child in self.split_legend.winfo_children():
            child.destroy()
        if busy:
            key = self.hotkey_var.get()
            length = self.recorder.length_s if self.recorder else None
            if busy == "recording":
                self._set_verdict(
                    "Recording.",
                    f"Play normally. Press {key} to stop"
                    + (f", or wait for {length} s." if length else "."),
                )
            else:
                self._set_verdict("Analyzing.", "Stopping PresentMon and reading the frames.")
            self._show_split(True)
            self.update_recording()
            for r in self.readouts:
                r.set(None, "", "recording" if busy == "recording" else "analyzing")
            self._fill_checks([], "Checks run when the capture ends.")
            self._fill_scope_notes(None)
            self.runs_panel.pack_forget()
            self._set_scope_title("live")
            self._set_scale("")
            self._paint_channels()
            return
        self._show_split(False)
        if not result:
            key = self.hotkey_var.get()
            length = (
                "until you press it again"
                if self.manual_var.get()
                else f"for {self.length_seconds()} s"
            )
            self._set_verdict(
                "No captures yet.",
                f"Start a game, press {key} and play normally. Frametrace records {length}, "
                "then shows the verdict here and copies the report to your clipboard.",
            )
            self.split.set(0, 0, 0)
            for r in self.readouts:
                r.set(None, "", "no data")
            self.scope.show(None, "NO CAPTURES YET")
            self._fill_checks(
                [],
                "Play the same scene each time (a benchmark map, replay or fixed route) so "
                "captures compare.",
            )
            self._fill_scope_notes(None)
            self.runs_panel.pack_forget()
            self._set_scope_title("")
            self._set_scale("")
            self._paint_channels()
            return

        head, sentence = summary.plain_verdict(result)
        self._set_verdict(head, sentence)
        b = result["analysis"]["bottleneck"]
        if b.get("available"):
            self.split.set(b["gpu_pct"], b["cpu_pct"], b["wait_pct"])
            items = []
            for key, name, pct, why in summary.split_legend(result):
                item = frame(self.split_legend, t, "surface1")
                items.append(item)
                swatch(item, t, key).pack(side="left", padx=(0, sp("sm")))
                label(item, t, name, font="caption", fg="text3", bg="surface1").pack(side="left")
                label(item, t, f"{pct:.0f}%", font="mono_xs", bg="surface1").pack(
                    side="left", padx=(sp("xs"), 0)
                )
                if why:  # the median time that explains the share
                    label(item, t, why, font="mono_xs", fg="text3", bg="surface1").pack(
                        side="left", padx=(sp("sm"), 0)
                    )
            self._flow(self.split_legend, items, px(24))
        else:
            self.split.set(0, 0, 0)
            silk(self.split_legend, t, "No GPU busy data", bg="surface1", fg="text3").pack(
                side="left"
            )
            cpu = b.get("median_cpu_busy_ms")
            if cpu is not None:
                label(self.split_legend, t, f"CPU busy {cpu:.2f} ms", font="mono_xs", fg="text3",
                      bg="surface1").pack(side="left", padx=(sp("md"), 0))  # fmt: skip
        values = summary.readouts(result)
        ordered = [v for _, vs in summary.readout_groups(values) for v in vs]
        for r, v in zip(self.readouts, ordered, strict=True):
            r.set(v.value, v.unit, v.sub, title=v.title)
        self._group_readouts([v.unit for v in ordered])
        self._fill_checks(result.get("checks", []), "")
        self._fill_scope_notes(result)
        self._fill_runs()
        self._set_scope_title("newest run that counts" if result.get("stack") else "")
        self.load_trace()

    def update_recording(self) -> None:
        """The scope's message while a capture runs; time left shows only in the top bar."""
        rec = self.recorder
        if not rec or rec.state not in ("recording", "stopping", "analyzing"):
            return
        message = (
            "RECORDING · THE TRACE APPEARS WHEN IT ENDS"
            if rec.state == "recording"
            else "ANALYZING · READING THE FRAMES"
        )
        if self.scope.trace is not None or self.scope.message != message:  # redraw on change only
            self.scope.show(None, message)

    def _fill_checks(self, checks: list[dict], empty: str) -> None:
        t = self.t
        p = self.checks_panel
        for child in p.winfo_children():
            child.destroy()
        head = frame(p, t, "surface1")
        head.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("sm")))
        silk(head, t, "Checks", bg="surface1").pack(side="left")
        if checks:
            ok = sum(1 for c in checks if c["level"] == "ok")
            warn = sum(1 for c in checks if c["level"] == "warn")
            label(
                head, t, f"{ok} ok · {warn} to look at", font="mono_xs", fg="text3", bg="surface1"
            ).pack(side="right")
        if not checks:
            RichText(p, t, empty, fg="text3").pack(fill="x", padx=sp("md"), pady=(0, sp("md")))
            return
        # what to look at first, in text1; a rule; then what's fine, quieter and closer together
        order = {"warn": 0, "info": 1, "ok": 2}
        before = None
        for c in sorted(checks, key=lambda c: order.get(c["level"], 3)):
            warn = c["level"] == "warn"
            if before == "warn" and not warn:
                rule(p, t).pack(fill="x", padx=sp("md"), pady=sp("sm"))
            before = c["level"]
            r = frame(p, t, "surface1")
            r.pack(fill="x", padx=sp("md"), pady=sp("xs") if warn else sp("2xs"))
            Lamp(r, t, c["level"]).pack(
                side="left", anchor="n", pady=(mid(t, "body_sm", px(8)), 0), padx=(0, sp("sm"))
            )
            RichText(r, t, c["text"], fg="text1" if warn else "text2").pack(
                side="left", fill="x", expand=True
            )
        frame(p, t, "surface1", height=sp("sm")).pack()

    def show_tab(self, name: str) -> None:
        if self.profile_key or self.view_tweaks or self.view_market:  # pages have no tabs
            return
        self.shown = name
        for page in (
            self.page_summary,
            self.page_text,
            self.page_game,
            self.page_system,
            self.page_compare,
            self.page_profile,
            self.page_tweaks,
            self.page_market,
        ):
            page.pack_forget()
        result = self.current_result()
        if name == "Summary":
            self.page_summary.pack(fill="both", expand=True)
            self.shown_text = self.report_text(result) if result else ""
        elif name == "Report" and result:
            self.set_text(self.report_text(result))
            self.page_text.pack(fill="both", expand=True)
        elif name == "Compare" and self.compare_keys():
            (fa, a), (fb, b) = self.compare_pair()
            self.fill_compare(fa, a, fb, b)
            self.page_compare.pack(fill="both", expand=True)
            self.shown_text = report.compare(a, b, self.goal_key(), self.target_fps())
        elif name == "System" and result:
            self.fill_system(result)
            self.page_system.pack(fill="both", expand=True)
            self.shown_text = self.report_text(result)
        elif name == "Game" and result:
            self.fill_game(result)
            self.page_game.pack(fill="both", expand=True)
            self.shown_text = self.report_text(result)
        self.copy_btn.set_text("Copy comparison" if name == "Compare" else "Copy report")
        self.compare_btn.set_enabled(bool(self.compare_keys()) and name != "Compare")

    def _fit_hint(self) -> None:
        """The hint beside the tabs shows only when it fits whole: a clipped hint reads wrong."""
        width = self.tabs.winfo_width()
        if width <= 1:
            return
        tabs = sum(lab.master.winfo_reqwidth() + sp("lg") for lab, _ in self.tabs.tabs.values())
        fits = tabs + self.tab_hint.winfo_reqwidth() <= width
        if fits and not self.tab_hint.winfo_manager():
            self.tab_hint.pack(side="right")
        elif not fits and self.tab_hint.winfo_manager():
            self.tab_hint.pack_forget()

    def _fit_scope_head(self) -> None:
        self.scope_head.fit()

    def _set_scale(self, text: str) -> None:
        self.scope_head.set_scale(text)

    def _flow(self, box: tk.Frame, items: list[tk.Widget], gap: int) -> None:
        """Items in a row, or one under another when the row doesn't fit the box."""
        state: dict = {"stacked": None}

        def lay(_e=None) -> None:
            if not all(w.winfo_exists() for w in items):  # redrawn since: a newer lay() rules
                return
            need = sum(w.winfo_reqwidth() for w in items) + gap * (len(items) - 1)
            stacked = need > box.winfo_width() > 1
            if stacked == state["stacked"]:
                return
            state["stacked"] = stacked
            for w in items:
                w.pack_forget()
            for i, w in enumerate(items):
                if stacked:
                    w.pack(side="top", anchor="w", pady=(0 if i == 0 else sp("xs"), 0))
                else:
                    w.pack(side="left", padx=(0 if i == 0 else gap, 0))

        box.bind("<Configure>", lay)
        lay()

    def compare_keys(self) -> list[Path]:
        """The two rows Compare shows: the two selected, or one row bound to a baseline with
        that baseline (A). Empty when there's nothing to compare."""
        if len(self.selected) == 2:
            return list(self.selected)
        if len(self.selected) != 1 or self.on_page:
            return []
        s = self.setups.get(self.selected[0])
        top = (s.parent or s) if s else None
        if top is None or not top.bound:
            return []
        return [top.layer.base.key, s.key]

    def against_baseline(self) -> bool:
        """Compare shows one row against its baseline (rather than two picked rows)."""
        return len(self.selected) == 1 and bool(self.compare_keys())

    def compare_pair(self) -> list[tuple[Path, dict]]:
        """The two compared rows: A is the reference, B the new run. Two picked rows go older
        first; a row against its baseline has the baseline as A.

        Each is (the run whose trace stands for the row, the row's result, runs combined).
        """
        pair = [(self.trace_folder(f), self.view_for(f)) for f in self.compare_keys()]
        if self.against_baseline():
            return pair
        return sorted(pair, key=lambda fr: fr[1]["capture"].get("started", ""))

    def fill_compare(self, fa: Path, a: dict, fb: Path, b: dict) -> None:
        t = self.t
        page = self.page_compare.inner
        for child in page.winfo_children():
            child.destroy()

        # capture chips: A is the stored reference, B the live trace
        chips = frame(page, t)
        chips.pack(fill="x", pady=(0, sp("sm")))
        chips.columnconfigure(0, weight=1, uniform="chip")
        chips.columnconfigure(1, weight=1, uniform="chip")
        for col, (name, res, key, role, f) in enumerate(
            (
                ("A", a, "ref", "Baseline" if self.against_baseline() else "Reference", fa),
                ("B", b, "ch1", "New run", fb),
            )
        ):
            chip = frame(chips, t, "surface1", border="border")
            chip.grid(row=0, column=col, sticky="nsew", padx=(0, sp("sm")) if col == 0 else 0)
            head = frame(chip, t, "surface1")
            head.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("sm")))
            swatch(head, t, key).pack(side="left", padx=(0, sp("sm")))
            silk(head, t, f"{name} · {role}", bg="surface1").pack(side="left")
            cap, s = res["capture"], res["analysis"]["stats"]
            line = frame(chip, t, "surface1")
            line.pack(fill="x", padx=sp("md"))
            setup = self.setup_for(f)
            if setup and setup.parent is not None and res.get("stack"):
                setup = setup.parent  # the bundle, shown by its newest run's trace
            named = setup and setup.kind in feed.NAMED
            mono = setup and setup.kind in ("settings", "system")
            # the value packs first and the name wraps beside it, so a long name never covers
            # the number; the meta line cuts with an ellipsis before "avg FPS"
            value = label(line, t, f"{s['avg_fps']:.1f}", font="mono_sm", bg="surface1")
            value.pack(side="right", anchor="n")
            title = label(
                line, t, setup.name if named else summary.title(res),
                font="mono_sm" if mono else "body_sm", bg="surface1", justify="left",
                anchor="w",
            )  # fmt: skip
            title.pack(side="left", fill="x", expand=True, anchor="w")
            line.bind(
                "<Configure>",
                lambda e, n=title, v=value: n.configure(
                    wraplength=max(px(80), e.width - v.winfo_reqwidth() - px(12))
                ),
            )
            st = res.get("stack")
            when, secs = summary.when(cap.get("started")), f"{s['duration_s']:.0f} s"
            meta = (
                f"{st['used']} runs · newest {when} · {secs} each"
                if st
                else f"{when} · {secs} · {s['frames']:,} frames"
            )
            row2 = frame(chip, t, "surface1")
            row2.pack(fill="x", padx=sp("md"), pady=(sp("2xs"), sp("sm_plus")))
            unit = label(row2, t, "avg FPS", font="mono_xs", fg="text3", bg="surface1")
            unit.pack(side="right")
            info = label(row2, t, meta, font="mono_xs", fg="text3", bg="surface1")
            info.pack(side="left")
            row2.bind(
                "<Configure>",
                lambda e, i=info, u=unit, m=meta: i.configure(
                    text=self._fit(m, "mono_xs", e.width - u.winfo_reqwidth() - px(12))
                ),
            )

        # verdict
        goal, target = report.resolve_goal(b, self.goal_key(), self.target_fps())
        head, items, notes = summary.compare_verdict(a, b, goal, target)
        v = frame(page, t, "surface1", border="border")
        v.pack(fill="x", pady=(0, sp("md")))
        self._rich(v, head, "heading", "readout", "text1", "text1").pack(
            anchor="w", padx=sp("md"), pady=(sp("md"), sp("sm"))
        )
        for status, phrase in items:
            r = frame(v, t, "surface1")
            r.pack(fill="x", padx=sp("md"), pady=(0, sp("sm")))
            level, word = {"better": ("ok", "Better"), "worse": ("warn", "Worse")}.get(
                status, ("idle", "Same")
            )
            Lamp(r, t, level).pack(
                side="left", anchor="n", pady=(mid(t, "body_sm", px(8)), 0), padx=(0, sp("sm"))
            )
            silk(r, t, word, bg="surface1", fg="text1", width=8, anchor="w").pack(
                side="left",
                anchor="n",
                pady=(mid(t, "body_sm", t.fonts["label"].metrics("linespace")), 0),
            )
            self._rich(r, phrase, "body_sm", "mono_sm", "text2", "text1").pack(side="left")
        scene = summary.scene_notes(a, b)  # not one scene: a warning, and it isn't shared
        for note in notes:
            r = frame(v, t, "surface1")
            r.pack(fill="x", padx=sp("md"), pady=(0, sp("sm")))
            Lamp(r, t, "warn" if note in scene else "info").pack(
                side="left", anchor="n", pady=(mid(t, "caption", px(8)), 0), padx=(0, sp("sm"))
            )
            if note in scene and self.sharing():
                note += " Not shared as a comparison."
            RichText(r, t, note, font="caption", mono="mono_xs", fg="text3", mono_fg="text2").pack(
                side="left", fill="x", expand=True
            )
        frame(v, t, "surface1", height=sp("sm")).pack()

        # what changed in the game between A and B
        self._fill_settings_changes(page, a, b, fb)

        # scope: REF A under CH1 B, FPS over frame time
        spanel = frame(page, t, "surface1", border="border")
        spanel.pack(fill="x", pady=(0, sp("md")))
        sh = PanelHead(spanel, t)
        sh.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("sm")))
        sh.set_title("FPS and frame time · A vs B", "FPS and frame time")
        self.compare_head, self.compare_scale = sh, sh.scale
        # a plain key, not chips: nothing here toggles (design decision O)
        for key, name in (("ch1", "CH1 B"), ("ref", "REF A")):
            item = frame(sh.chips, t, "surface1")
            item.pack(side="right", padx=(sp("md"), 0))
            swatch(item, t, key).pack(side="left", padx=(0, sp("sm")))
            label(item, t, name, font="mono_xs", fg="text2", bg="surface1").pack(side="left")
        self.compare_scope = Scope(spanel, t, height=184)
        self.compare_scope.channels.update(ch2=False, ch3=False)
        self.compare_scope.pack(fill="x", padx=sp("md"), pady=(0, sp("md")))
        self.compare_folders = (fa, fb)
        self.draw_compare_scope()
        self.note_comparison(fa, fb)

        # deltas
        d = frame(page, t, "surface1", border="border")
        d.pack(fill="x", pady=(0, sp("md")))
        dh = frame(d, t, "surface1")
        dh.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("xs")))
        silk(dh, t, "Changes from A to B", bg="surface1").pack(side="left")
        label(
            dh, t, "SAME = inside run-to-run noise", font="mono_xs", fg="text3", bg="surface1"
        ).pack(side="right")
        grid = frame(d, t, "surface1")
        grid.pack(fill="x", padx=sp("md"), pady=(0, sp("sm_plus")))
        # the bar takes the spare width, so on a wide window the numbers stay by their names
        grid.columnconfigure(0, minsize=px(150))
        # when the panel narrows the bar gives way first (down to 48 px), then the A column
        # goes: the status word is never cut (design audit S4-03)
        grid.columnconfigure(3, weight=1, minsize=px(48))
        self._delta_a: list[tk.Widget] = []
        heads = ("A", "B", "", "Change", "")
        row = 0
        for col, text in enumerate(heads, start=1):
            if text:
                head = silk(grid, t, text, bg="surface1", fg="text3", anchor="e")
                head.grid(
                    row=row,
                    column=col,
                    sticky="e" if col != 5 else "w",
                    padx=(0, sp("md") if col == 2 else sp("sm_plus") if col == 4 else 0),
                )
                if col == 1:
                    self._delta_a.append(head)
        row += 1
        for group, deltas in summary.compare_deltas(a, b):
            silk(grid, t, group, bg="surface1", fg="text3").grid(
                row=row, column=0, columnspan=6, sticky="w", pady=(sp("sm_plus"), sp("xs"))
            )
            row += 1
            for i, delta in enumerate(deltas):
                if i:
                    rule(grid, t).grid(row=row, column=0, columnspan=6, sticky="ew")
                    row += 1
                self._delta_row(grid, row, delta)
                row += 1

        def fit_deltas(_e=None, grid=grid, cells=self._delta_a) -> None:
            w = grid.winfo_width()
            if w <= 1 or not cells:
                return
            shown = cells[0].winfo_manager() == "grid"
            spare = px(120) - px(48)  # what the bars give up before the A column goes
            a_w = max(c.winfo_reqwidth() for c in cells)
            need = grid.winfo_reqwidth() - spare + (0 if shown else a_w)
            if need <= w and not shown:
                for c in cells:
                    c.grid()
            elif need > w and shown:
                for c in cells:
                    c.grid_remove()

        grid.bind("<Configure>", fit_deltas, add="+")

        # where the frames went
        bn = frame(page, t, "surface1", border="border")
        bn.pack(fill="x", pady=(0, sp("md")))
        silk(bn, t, "Where the frames waited", bg="surface1").pack(
            anchor="w", padx=sp("md"), pady=(sp("sm_plus"), sp("sm"))
        )
        for name, res in (("A", a), ("B", b)):
            bk = res["analysis"]["bottleneck"]
            r = frame(bn, t, "surface1")
            r.pack(fill="x", padx=sp("md"), pady=(0, sp("sm")))
            label(r, t, name, font="mono_sm", fg="text2", bg="surface1", width=2, anchor="w").pack(
                side="left"
            )
            if bk.get("available"):
                legend = frame(r, t, "surface1")
                legend.pack(side="right")
                for key, word, pct in (
                    ("ch2", "GPU", bk["gpu_pct"]),
                    ("ch3", "CPU", bk["cpu_pct"]),
                    ("text4", "waiting", bk["wait_pct"]),
                ):
                    swatch(legend, t, key).pack(side="left", padx=(sp("sm_plus"), sp("xs")))
                    label(legend, t, word, font="caption", fg="text3", bg="surface1").pack(
                        side="left"
                    )
                    label(
                        legend, t, f"{pct:.0f}%", font="mono_xs", bg="surface1", width=4, anchor="e"
                    ).pack(side="left", padx=(sp("xs"), 0))
                bar = SplitBar(r, t)
                bar.pack(side="left", fill="x", expand=True, padx=(sp("sm"), sp("sm")))
                bar.set(bk["gpu_pct"], bk["cpu_pct"], bk["wait_pct"])
            else:
                label(r, t, "no GPU busy data", font="mono_xs", fg="text3", bg="surface1").pack(
                    side="left", padx=sp("sm")
                )
        frame(bn, t, "surface1", height=sp("xs")).pack()

        # system changes
        sy = frame(page, t, "surface1", border="border")
        sy.pack(fill="x", pady=(0, sp("md")))
        silk(sy, t, "System changes", bg="surface1").pack(
            anchor="w", padx=sp("md"), pady=(sp("sm_plus"), sp("sm"))
        )
        changes = summary.system_changes(a, b)
        if not changes:
            r = frame(sy, t, "surface1")
            r.pack(fill="x", padx=sp("md"), pady=(0, sp("md")))
            Lamp(r, t, "ok").pack(side="left", padx=(0, sp("sm")))
            label(
                r,
                t,
                "No system differences: same hardware, drivers and Windows settings.",
                fg="text2",
                bg="surface1",
            ).pack(side="left")
        key_w = self._silk_width(name for name, _, _ in changes) + px(24)
        for i, (name, va, vb) in enumerate(changes):
            if i:
                rule(sy, t).pack(fill="x", padx=sp("md"))
            r = frame(sy, t, "surface1")
            r.pack(fill="x", padx=sp("md"), pady=sp("sm"))
            Lamp(r, t, "info").pack(side="left", padx=(0, sp("sm")))
            cell = frame(r, t, "surface1", width=key_w, height=px(16))
            cell.pack(side="left")
            cell.pack_propagate(False)
            silk(cell, t, name, bg="surface1", anchor="w").pack(side="left")
            label(r, t, va, font="mono_sm", fg="text3", bg="surface1").pack(side="left")
            label(r, t, "  →  ", font="mono_sm", fg="text4", bg="surface1").pack(side="left")
            label(r, t, vb, font="mono_sm", bg="surface1").pack(side="left")
        if changes:
            frame(sy, t, "surface1", height=sp("sm")).pack()
        self.page_compare.to_top()

    def _fill_settings_changes(self, page, a: dict, b: dict, fb: Path | None = None) -> None:
        """In-game settings that differ between A and B, read from the game's config."""
        t = self.t
        box = frame(page, t, "surface1", border="border")
        box.pack(fill="x", pady=(0, sp("md")))
        silk(box, t, "In-game settings changed", bg="surface1").pack(
            anchor="w", padx=sp("md"), pady=(sp("sm_plus"), sp("sm"))
        )
        changes = summary.settings_changes(a, b)
        if not changes:
            text = (
                "Not read for this game: tell the AI what you changed."
                if changes is None
                else "No change in the game's settings file."
            )
            r = frame(box, t, "surface1")
            r.pack(fill="x", padx=sp("md"), pady=(0, sp("md")))
            Lamp(r, t, "info" if changes is None else "ok").pack(side="left", padx=(0, sp("sm")))
            label(r, t, text, fg="text2", bg="surface1").pack(side="left")
            if changes is None and fb is not None:
                self._advice_row(box, fb, b)
            return
        mono = t.fonts["mono_sm"]
        key_w = max(mono.measure(k) for k, _, _ in changes) + px(24)
        for i, (key, va, vb) in enumerate(changes):
            if i:
                rule(box, t).pack(fill="x", padx=sp("md"))
            r = frame(box, t, "surface1")
            r.pack(fill="x", padx=sp("md"), pady=sp("sm"))
            Lamp(r, t, "info").pack(side="left", padx=(0, sp("sm")))
            cell = frame(r, t, "surface1", width=key_w, height=px(18))
            cell.pack(side="left")
            cell.pack_propagate(False)
            label(cell, t, key, font="mono_sm", fg="text2", bg="surface1", anchor="w").pack(
                side="left"
            )
            label(r, t, va, font="mono_sm", fg="text3", bg="surface1").pack(side="left")
            label(r, t, "  →  ", font="mono_sm", fg="text4", bg="surface1").pack(side="left")
            label(r, t, vb, font="mono_sm", bg="surface1").pack(side="left")
        frame(box, t, "surface1", height=sp("sm")).pack()
        if fb is not None:
            self._advice_row(box, fb, b)

    def _advice_row(self, box, fb: Path, b: dict) -> None:
        """Who suggested the changes: kept with B, and shared with the dataset when sharing is on
        (which AI's advice works is one of the things the data should show)."""
        t = self.t
        rule(box, t).pack(fill="x", padx=sp("md"))
        r = frame(box, t, "surface1")
        r.pack(fill="x", padx=sp("md"), pady=(sp("sm"), sp("sm_plus")))
        label(r, t, "Changes suggested by", fg="text2", bg="surface1").pack(
            side="left", padx=(0, sp("sm_plus"))
        )
        current = (b.get("user") or {}).get("advice") or ""
        var = tk.StringVar(value=current or "—")
        box_ = ttk.Combobox(
            r,
            textvariable=var,
            values=["—", *share.ADVICE],
            state="readonly",
            width=18,
            font=t.fonts["body_sm"],
        )
        box_.pack(side="left")

        def chosen(_e=None) -> None:
            value = var.get()
            self._save_user([fb], advice=None if value == "—" else value)

        box_.bind("<<ComboboxSelected>>", chosen)

    def _silk_width(self, names) -> int:
        """Widest silk-screen label among names, in pixels (column for label/value rows)."""
        font = self.t.fonts["label"]
        return max((font.measure(track(str(n).upper())) for n in names), default=0)

    def _rich(self, parent, text: str, font: str, mono: str, fg: str, mono_fg: str) -> tk.Frame:
        """One line with words in Plex Sans and the numbers in Plex Mono."""
        t, bg = self.t, parent.cget("bg")
        line = tk.Frame(parent, bg=bg)
        for part, is_num in summary.number_runs(text):
            tk.Label(
                line,
                text=part.replace(" ", "\u00a0") if is_num else part,
                font=t.fonts[mono if is_num else font],
                fg=t.c[mono_fg if is_num else fg],
                bg=bg,
                bd=0,
                padx=0,
                pady=0,
            ).pack(side="left", anchor="s")
        return line

    def _delta_row(self, grid: tk.Frame, row: int, d: summary.Delta) -> None:
        t = self.t
        status = d.status
        level, word = {
            "better": ("ok", "BETTER"),
            "worse": ("warn", "WORSE"),
            "same": ("idle", "SAME"),
            "changed": ("info", "CHANGED"),
        }.get(status, ("idle", "N/A"))
        unit = f" {d.unit}" if d.unit != "%" else "%"
        label(grid, t, d.label, fg="text2", bg="surface1", anchor="w").grid(
            row=row, column=0, sticky="w", pady=sp("sm")
        )
        a = label(
            grid, t, d.fmt(d.a) + unit, font="mono_sm", fg="text3", bg="surface1", anchor="e",
            width=11,
        )  # fmt: skip
        a.grid(row=row, column=1, sticky="e")
        self._delta_a.append(a)
        label(grid, t, d.fmt(d.b) + unit, font="mono_sm", bg="surface1", anchor="e", width=11).grid(
            row=row, column=2, sticky="e", padx=(sp("sm"), sp("md"))
        )
        span = 1.0 if d.absolute else 25.0
        DeltaBar(grid, t, d.change, status, width=120, span=span).grid(
            row=row, column=3, sticky="ew"
        )
        label(
            grid,
            t,
            d.change_text(),
            font="mono_sm",
            fg="text1" if status in ("better", "worse") else "text3",
            bg="surface1",
            anchor="e",
            width=9,
        ).grid(row=row, column=4, sticky="e", padx=(sp("sm_plus"), sp("sm_plus")))
        cell = frame(grid, t, "surface1")
        cell.grid(row=row, column=5, sticky="w")
        Lamp(cell, t, level).pack(side="left", padx=(0, sp("sm")))
        silk(
            cell,
            t,
            word,
            bg="surface1",
            fg="text1" if status in ("better", "worse") else "text3",
            width=9,
            anchor="w",
        ).pack(side="left")

    def draw_compare_scope(self) -> None:
        if not self.compare_scope or not getattr(self, "compare_folders", None):
            return
        fa, fb = self.compare_folders
        for f in (fa, fb):
            if f not in self.traces:
                self._request_trace(f)
        ta, tb = self.traces.get(fa), self.traces.get(fb)
        if fa in self.traces and fb in self.traces:
            if tb is None:
                self.compare_scope.show(None, "NO TRACE FOR CAPTURE B")
            else:
                self.compare_scope.show(tb, ref=ta)
        else:
            self.compare_scope.show(None, "READING FRAMES")
        try:
            self.compare_head.set_scale(self.compare_scope.scale_text())
        except (AttributeError, tk.TclError):
            pass

    def set_text(self, text: str) -> None:
        """The report, as copied: section heads brighter, status markers coloured."""
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        for i, line in enumerate(text.splitlines()):
            if i == 0 or line.startswith(("Frametrace report", "Frametrace compare")):
                self.text.insert("end", line + "\n", ("title",))
            elif line.startswith("## "):
                self.text.insert("end", line + "\n", ("head",))
            elif line.startswith(("[!]", "[ok]")):
                marker, _, rest = line.partition("]")
                tag = "warn" if marker == "[!" else "ok"
                self.text.insert("end", marker + "]", (tag,))
                self.text.insert("end", rest + "\n")
            elif line.startswith(("(", "Detected via")):
                self.text.insert("end", line + "\n", ("dim",))
            else:
                self.text.insert("end", line + "\n")
        self.text.configure(state="disabled")
        self.text.yview_moveto(0)
        self.shown_text = text

    def report_text(self, result: dict) -> str:
        return report.render(result, self.goal_key(), self.target_fps())

    def fill_system(self, result: dict) -> None:
        lines = report.render_system(result.get("system") or {})
        self._fill_sections(self.page_system, summary.system_sections(lines))

    def fill_game(self, result: dict) -> None:
        self._fill_sections(
            self.page_game, summary.game_sections(result), mono_keys={"In-game settings"}
        )

    def _fill_sections(self, page, sections, mono_keys: set[str] = frozenset()) -> None:
        """Bordered sections of key/value rows (System and Game tabs)."""
        inner = page.inner
        for child in inner.winfo_children():
            child.destroy()
        mono = self.t.fonts["mono_sm"]
        key_w = px(24) + max(
            self._silk_width(
                k for title, rows in sections if title not in mono_keys for k, _ in rows
            ),
            max(
                (
                    mono.measure(k)
                    for title, rows in sections
                    if title in mono_keys
                    for k, _ in rows
                ),
                default=0,
            ),
        )
        for title, rows in sections:
            note = "at capture time" if title == "Hardware" else ""
            self._section_box(inner, title, rows, key_w, title in mono_keys, note)
        page.to_top()

    def _section_box(
        self, parent, title: str, rows, key_w: int, mono: bool = False, note: str = ""
    ) -> tk.Frame:
        """A bordered panel of key/value rows."""
        t = self.t
        box = frame(parent, t, "surface1", border="border")
        box.pack(fill="x", pady=(0, sp("md")))
        head = frame(box, t, "surface1")
        head.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("sm")))
        silk(head, t, title, bg="surface1").pack(side="left")
        if note:
            label(head, t, note, font="mono_xs", fg="text3", bg="surface1").pack(side="right")
        for i, (k, v) in enumerate(rows):
            if i:
                rule(box, t).pack(fill="x", padx=sp("md"))
            r = frame(box, t, "surface1")
            r.pack(fill="x", padx=sp("md"), pady=sp("sm"))
            r.columnconfigure(0, minsize=key_w)
            r.columnconfigure(1, weight=1)
            if mono and k not in ("Read from", "Source"):
                key = label(r, t, k, font="mono_sm", fg="text2", bg="surface1", anchor="w")
            else:
                key = silk(r, t, k, bg="surface1", anchor="w")
            key.grid(row=0, column=0, sticky="nw", pady=(sp("2xs"), 0))
            fg = "text3" if v in ("unknown", "?") else "text1"  # read, so not text4
            prose = "body_sm" if not k else "mono_sm"  # a note, not a value
            RichText(r, t, v, font=prose, mono="mono_sm", fg=fg, mono_fg=fg).grid(
                row=0, column=1, sticky="ew"
            )
        frame(box, t, "surface1", height=sp("sm")).pack()
        return box

    # --- system tweaks: switch, measure, put back (tweaks.py, testqueue.py) -------------------

    @property
    def queue_on(self) -> bool:
        """The test queue shows only with the test_queue setting (Melvin's, for measuring
        tweaks to build presets) or while a queue runs. Users apply presets instead."""
        return bool(self.settings.get("test_queue")) or self.tweak_queue is not None

    def open_tweaks(self) -> None:
        self.view_tweaks = True
        self.view_market = False
        self.profile_key = None
        self.render_rail()
        self.render_main()
        self.read_tweaks()

    def read_tweaks(self) -> None:
        """Every tweak's state, read on a worker: bcdedit and Get-MMAgent take a moment."""
        if self.tweak_reading:
            return
        self.tweak_reading = True

        paths = [path for _, path in self.game_paths()]

        def work() -> None:
            machine = self.tweak_machine or tweaks.detect()
            states, x3d = self._read_tweak_states(paths, machine)
            self.events.put(("tweak_states", {"states": states, "machine": machine, "x3d": x3d}))

        threading.Thread(target=work, daemon=True).start()

    def tweak_action(self, action: str, ids: list[str], every=False, doing="") -> None:
        """Switch (on, off) or restore tweaks on a worker; Windows asks for administrator
        rights (UAC) when a change needs them and Frametrace doesn't have them."""
        if self.tweak_busy:
            return
        self.tweak_busy = doing or "Switching…"
        self.tweak_error = None
        self._refresh_tweaks()

        paths = [path for _, path in self.game_paths()]
        machine = self.tweak_machine

        def work() -> None:
            try:
                out = tweaks.run(action, ids, every)
            except (OSError, tweaks.TweakError) as e:
                out = {"ok": False, "error": str(e), "done": []}
            states, x3d = self._read_tweak_states(paths, machine)
            self.events.put((
                "tweaked",
                {"action": action, "ids": ids, "outcome": out, "states": states, "x3d": x3d},
            ))  # fmt: skip

        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def _read_tweak_states(paths: list[str], machine: tweaks.Machine | None):
        """(every tweak's state, the per-game ones for these exes included; the X3D check on
        a two-CCD X3D CPU), on a worker."""
        try:
            states = tweaks.probe()
        except (OSError, tweaks.TweakError):
            states = None
        if states is not None and paths:
            try:
                states.update(tweaks.probe_games(paths))
            except (OSError, tweaks.TweakError):
                pass
        x3d = None
        if machine is not None and machine.x3d_dual:
            try:
                x3d = tweaks.probe_x3d()
            except (OSError, tweaks.TweakError):
                x3d = None
        return states, x3d

    def game_paths(self) -> list[tuple[str, str]]:
        """(name, exe path) of the captured games, newest first, at most six: the games the
        per-game tweaks are offered for."""
        out, seen = [], set()
        for _, r in self.captures:
            g = r.get("game") or {}
            path = g.get("path")
            if not isinstance(path, str) or not path.strip() or path.casefold() in seen:
                continue
            seen.add(path.casefold())
            name = g.get("name") or str(g.get("exe") or "").removesuffix(".exe") or path
            out.append((name, path))
            if len(out) == 6:
                break
        return out

    def tweaked(self, p: dict) -> None:
        """A switch or restore finished: new states, and the queue's next step."""
        self.tweak_busy = None
        out = p["outcome"]
        if p["states"] is not None:
            self.tweak_states = p["states"]
        self.x3d_status = p.get("x3d") or self.x3d_status
        q = self.tweak_queue
        step = q.step if q else None
        if step is not None and step.kind == "tweak" and step.tweak in out.get("done", []):
            step.switched = p["action"] != q.put_back(step.tweak)
            q.save()
        if out.get("ok"):
            self.queue_paused = False
            self.queue_next()
        else:
            self.tweak_error = out.get("error") or "Windows refused the change."
            self.queue_paused = q is not None
        self._refresh_tweaks()

    def _refresh_tweaks(self) -> None:
        busy = self.recorder and self.recorder.state in ("recording", "stopping", "analyzing")
        if self.view_tweaks and not busy:
            self.render_main()

    def flip_tweak(self, tw: tweaks.Tweak) -> None:
        """The switch: on, or back. Back is what was there before Frametrace changed it, or
        Windows' default for a tweak that was on before Frametrace saw it."""
        st = (self.tweak_states or {}).get(tw.id)
        if st == tweaks.ON:
            action = "restore" if tw.id in tweaks.Store.load().applied else "off"
        else:
            action = "on"
        verb = {"on": "Switching on", "off": "Switching off", "restore": "Putting back"}[action]
        self.tweak_action(action, [tw.id], doing=f"{verb} {tw.setting}…")

    def restore_tweak(self, tw: tweaks.Tweak) -> None:
        self.tweak_action("restore", [tw.id], doing=f"Putting back {tw.setting}…")

    def apply_preset(self, preset: tweaks.Preset) -> None:
        """Switch on every tweak of a preset that isn't on yet: one UAC prompt for all."""
        ids = tweaks.preset_switch(preset, self.tweak_states or {}, self.tweak_machine)
        if ids:
            self.tweak_action("on", ids, doing=f"Applying {preset.name}…")

    def restore_preset(self, preset: tweaks.Preset) -> None:
        ids = tweaks.preset_restore(preset, tweaks.Store.load())
        if ids:
            self.tweak_action("restore", ids, doing=f"Putting back {preset.name}…")

    def restore_all_tweaks(self) -> None:
        self.tweak_action("restore", [], every=True, doing="Putting every tweak back…")

    def pick_tweak(self, tid: str, on: bool) -> None:
        """Tick a tweak for the test queue."""
        if on:
            self.test_pick.add(tid)
        else:
            self.test_pick.discard(tid)
        self.settings["tweak_pick"] = sorted(self.test_pick)
        save_settings(self.settings)
        self._paint_queue_start()

    def pick_all(self, on: bool) -> None:
        states = self.tweak_states or {}
        self.test_pick = {
            tw.id for tw in tweaks.CATALOG if on and self._testable(tw, states.get(tw.id))
        }
        self.settings["tweak_pick"] = sorted(self.test_pick)
        save_settings(self.settings)
        self.render_main()

    def _testable(self, tw: tweaks.Tweak, st: str | None) -> bool:
        if tw.group == tweaks.GAME_GROUP:  # the quick test has no game; the queue is global
            return False
        if st in (tweaks.MISSING, tweaks.PENDING) or tweaks.gate(tw, self.tweak_machine):
            return False
        return st != tweaks.ON or tw.off_known

    def _paint_queue_start(self) -> None:
        w = self.queue_widgets
        if "start" not in w:
            return
        states = self.tweak_states or {}
        n = sum(1 for tw in tweaks.CATALOG if tw.id in self.test_pick)
        quick = self.queue_mode_var.get() == testqueue.QUICK
        bench = quick or bool(self.benchmark_var.get().strip())
        ok = bool(n and bench and states and not self.tweak_busy)
        w["start"].set_enabled(ok)
        w["count"].configure(text=f"{n} ticked")

    def start_queue(self) -> None:
        states = self.tweak_states or {}
        ids = [tw.id for tw in tweaks.CATALOG if tw.id in self.test_pick]
        mode = self.queue_mode_var.get()
        bench = self.benchmark_var.get().strip()
        if not ids or not states or (mode == testqueue.BENCH and not bench):
            return
        runs = int(self.queue_runs_var.get())
        self.settings["queue_runs"], self.settings["queue_mode"] = runs, mode
        save_settings(self.settings)
        held = list(tweaks.Store.load().applied)
        q = testqueue.Queue.plan(ids, states, runs, bench, held, mode)
        if not q.tested:
            why = "; ".join(f"{tweaks.get(t).setting}: {r}" for t, r in q.skipped.items())
            self.tweak_error = f"None of the ticked tweaks can be tested ({why})."
            self.render_main()
            return
        q.save()
        self.tweak_queue, self.queue_paused, self.queue_note = q, False, None
        self.tweak_error = None
        self.queue_next()
        self.render_main()

    def stop_queue(self) -> None:
        """End the queue; a tweak it switched is put back. Counted runs stay as they are."""
        q = self.tweak_queue
        if q is None:
            return
        step = q.step
        self.remember_queue(q)  # the tweaks it finished keep their results
        self.tweak_queue, self.queue_paused, self.queue_note = None, False, None
        q.drop()
        if step is not None and step.kind == "tweak" and step.switched and step.tweak:
            back = q.put_back(step.tweak)
            self.tweak_action(back, [step.tweak], doing=f"Putting back {step.tweak}…")
        else:
            self.render_main()

    def restart_windows(self) -> None:
        """Restart Windows for the queue. Frametrace opens itself once afterwards (RunOnce),
        reads the queue and carries on. No /f and no delay: an app with unsaved work can
        still stop the restart."""
        if sys.platform != "win32":
            return
        import winreg

        exe = Path(sys.executable)
        pyw = exe.with_name("pythonw.exe")
        cwd = Path(__file__).resolve().parent.parent
        command = f'cmd /c cd /d "{cwd}" && start "" "{pyw if pyw.exists() else exe}" -m frametrace'
        try:
            path = r"Software\Microsoft\Windows\CurrentVersion\RunOnce"
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
                winreg.SetValueEx(key, "Frametrace", 0, winreg.REG_SZ, command)
            subprocess.run(["shutdown", "/r", "/t", "0"], check=False, creationflags=0x08000000)
        except OSError as e:
            self.tweak_error = f"Couldn't restart Windows: {e}"
            self.render_main()

    def retry_queue(self) -> None:
        self.queue_paused = False
        self.tweak_error = None
        self.queue_next()
        self.render_main()

    def queue_results(self) -> None:
        """The queue is done: its baseline's page ranks every tweak for the goal."""
        q = self.tweak_queue
        layer = q.layer if q else None
        self.close_queue()
        if layer:
            self.open_profile(LAYER_PAGE + self.renamed.get(layer, layer))

    def close_queue(self) -> None:
        if self.tweak_queue is not None:
            self.tweak_queue.drop()
        self.tweak_queue, self.queue_note = None, None
        self.render_main()

    def queue_next(self) -> None:
        """Do the queue's next step that needs no one (switch, put back), or show what the
        user does now (record, restart Windows)."""
        q = self.tweak_queue
        if q is None or self.tweak_busy or self.tweak_states is None or self.queue_paused:
            return
        action, arg = q.todo(self.tweak_states)
        while action == testqueue.NEXT:
            q.advance()
            q.save()
            action, arg = q.todo(self.tweak_states)
        if action == testqueue.SWITCH and q.step is not None:
            doing = q.instruction(action, arg, self.hotkey_var.get())
            self.tweak_action(q.step.target or tweaks.ON, [arg], doing=doing)
        elif action == testqueue.RESTORE:
            doing = q.instruction(action, arg, self.hotkey_var.get())
            self.tweak_action(q.put_back(arg), [arg], doing=doing)
        elif action == testqueue.TEST:
            self.run_quick_test()
        elif action == testqueue.DONE:
            if q.quick and not q.saved_to:
                self.save_quick_results(q)
            if not q.remembered:
                self.remember_queue(q)
        elif action == testqueue.RECORD:
            tag = self.benchmark_var.get().casefold().split()
            if tag != q.benchmark.casefold().split():
                self.benchmark_var.set(q.benchmark)  # the queue's runs carry its benchmark tag
                self.apply_benchmark()

    QUICK_SETTLE_S = 90  # after Windows starts, startup work would read as the tweak's cost

    def run_quick_test(self) -> None:
        """One system test (systest.py) in its own process, on a worker; its result counts
        for the queue's step when it comes back."""
        q = self.tweak_queue
        if q is None or self.tweak_busy:
            return
        booted = tweaks.boot_time()
        wait = self.QUICK_SETTLE_S - (time.time() - booted) if booted else 0
        if wait > 0:
            self.tweak_busy = (
                f"Windows started a moment ago: the test starts in `{int(wait) + 1}` s, once "
                "startup work has settled."
            )
            self.root.after(int(wait * 1000) + 500, self._settled)
            self._refresh_tweaks()
            return
        self.tweak_busy = q.instruction(testqueue.TEST, None, self.hotkey_var.get())

        def work() -> None:
            try:
                out = {"ok": True, "result": systest.run_process()}
            except (OSError, ValueError, subprocess.SubprocessError) as e:
                out = {"ok": False, "error": str(e)}
            self.events.put(("systest", out))

        threading.Thread(target=work, daemon=True).start()
        self._refresh_tweaks()

    def _settled(self) -> None:
        self.tweak_busy = None
        self.queue_next()
        self._refresh_tweaks()

    def quick_tested(self, p: dict) -> None:
        """A system test came back: count it, then the queue's next step."""
        self.tweak_busy = None
        q = self.tweak_queue
        if q is not None and q.step is not None:
            if p.get("ok"):
                q.add_test(p["result"])
                q.save()
                self.queue_paused = False
                self.queue_next()
            else:
                self.tweak_error = f"The system test failed: {p.get('error') or 'no result'}"
                self.queue_paused = True
        self._refresh_tweaks()

    def systests_dir(self) -> Path:
        """Documents\\Frametrace\\system-tests: finished quick tests, shared when sharing is on."""
        return (self.captures_root or capture.DEFAULT_ROOT).parent / "system-tests"

    def save_quick_results(self, q: testqueue.Queue) -> None:
        """The finished quick queue, with this PC's hardware and Windows settings (as a capture
        records them), in system-tests; sharing sends it when it's on."""
        folder = self.systests_dir()
        path = folder / f"{systest.now_stamp()}-tweaks.json"
        record = q.as_record()
        if self.system is not None:
            record["system"] = self.system.to_dict()
            if self.tweak_states is not None:
                record["system"]["tweaks"] = dict(self.tweak_states)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(record, indent=1), encoding="utf-8")
            q.saved_to = str(path)
            q.save()
        except OSError as e:
            self.tweak_error = f"Couldn't save the results: {e}"
            return
        self.kick_share()

    def hardware(self) -> dict:
        """This PC's CPU and main GPU, to tell a result from another PC's (or an old GPU)."""
        info = self.system
        if info is None:
            return {}
        names = [g.name for g in info.gpus if g.name]
        discrete = [n for n in names if re.search(r"\b(RTX|GTX|Radeon RX|RX \d|Arc [AB]\d)", n)]
        return {"cpu": info.cpu, "gpu": (discrete or names or [None])[0]}

    def remember_queue(self, q: testqueue.Queue) -> None:
        """Put each finished tweak's result on the System tweaks page (tweak-results.json)."""
        hw = self.hardware()
        entries = q.quick_entries(hw) if q.quick else self.bench_entries(q, hw)
        try:
            testqueue.remember(entries)
        except OSError as e:
            self.tweak_error = f"Couldn't keep the results: {e}"
            return
        q.remembered = True
        if self.tweak_queue is q:
            q.save()

    def bench_entries(self, q: testqueue.Queue, hw: dict) -> dict[str, dict]:
        """Benchmark mode: each finished tweak as the baseline page ranks it for the goal."""
        found = self.layer_for(LAYER_PAGE + self.renamed.get(q.layer or "", q.layer or ""))
        if not q.layer or found is None:
            return {}
        h, layer = found
        ls = feed.layer_summary(h, layer, goals.get(self.goal_key()), self.target_fps())
        out = {}
        for step in q.finished():
            first = step.runs[0] if step.runs else None
            row = next(
                (
                    r for r in ls.rows
                    if r.setup.bundle == first or first in {f.name for f, _ in r.setup.runs}
                ),
                None,
            )  # fmt: skip
            if row is None or not step.tweak:
                continue
            if row.status in ("better", "worse", "same"):
                verdict = row.status
                line = f"{ls.decides or 'goal'} {row.change_text} ({row.status})"
            else:
                verdict, line = "same", "not comparable with the baseline"
            out[step.tweak] = testqueue.entry(
                testqueue.BENCH, len(step.runs), q.label(step), verdict, line, hw,
                benchmark=q.benchmark, layer=q.layer,
            )  # fmt: skip
        return out

    def open_quick_results(self) -> None:
        q = self.tweak_queue
        if q is not None and q.saved_to:
            _open(Path(q.saved_to).parent)

    def queue_capture(self, folder: Path) -> None:
        """A capture finished while the queue runs: count it for the step, or say why not."""
        q = self.tweak_queue
        if q is not None and q.quick:  # the quick test counts its own runs, not captures
            return
        try:
            result = self.result_for(folder)
        except StopIteration:
            return
        if q is None:
            return
        reason = q.check(result)
        if reason:
            self.queue_note = f"That run didn't count: {reason}."
        else:
            fields = q.add(folder.name, result)
            q.save()
            self.queue_note = None
            recorded = (result.get("system") or {}).get("tweaks")
            if isinstance(recorded, dict) and self.tweak_states is not None:
                self.tweak_states.update(recorded)
            if q.layer == folder.name:
                self.toggle_layer(folder.name, True)
            self._write_user([([folder], fields)])
            self.queue_next()
        self.open_tweaks()

    def tweaks_text(self, states: dict | None, store: tweaks.Store) -> str:
        """The page as text, for an AI or a forum post."""
        if states is None:
            return ""
        lines = ["System tweaks on this PC (Frametrace)"]
        results, hw = testqueue.load_results(), self.hardware()
        for group in tweaks.GROUPS:
            lines.append(f"{group}:")
            for tw in (tw for tw in tweaks.CATALOG if tw.group == group):
                st = states.get(tw.id, tweaks.UNKNOWN)
                mark = " (changed by Frametrace)" if tw.id in store.applied else ""
                lines.append(f"- {tw.setting}: {tw.word(st)}{mark}")
                if tw.id in results:
                    tested = testqueue.tested_line(results[tw.id], hw).replace("`", "")
                    lines.append(f"  {tested}")
        for name, path in self.game_paths():
            lines.append(f"Per game, {name}:")
            for tw in tweaks.game_tweaks([path]):
                st = states.get(tw.id, tweaks.UNKNOWN)
                mark = " (changed by Frametrace)" if tw.id in store.applied else ""
                lines.append(f"- {tw.setting}: {tw.word(st)}{mark}")
        m = self.tweak_machine
        if m is not None and m.x3d_dual and self.x3d_status:
            lines.append("X3D check:")
            lines += [f"- {'ok' if ok else 'check'}: {words}" for ok, words in self.x3d_status]
        return "\n".join(lines)

    def render_tweaks(self) -> None:
        """The System tweaks page in the main column: no tabs, one page."""
        states = self.tweak_states
        store = tweaks.Store.load()
        n = len(tweaks.CATALOG)
        if states is None:
            sub = "Reading this PC's settings…"
        else:
            changed = len(store.applied)
            sub = f"{n} Windows settings · {changed} changed by Frametrace"
        self._header("ST", "System tweaks", sub, [])
        self.tabs.pack_forget()
        for page in (
            self.page_summary, self.page_text, self.page_game, self.page_system,
            self.page_compare, self.page_profile,
        ):  # fmt: skip
            page.pack_forget()
        self.fill_tweaks(states, store)
        self.page_tweaks.pack(fill="both", expand=True)
        self.shown = "Tweaks"
        self.shown_text = self.tweaks_text(states, store)
        self.copy_btn.set_text("Copy tweaks")
        q = self.tweak_queue
        if q is not None and q.quick and q.step is None:
            self.shown_text = q.results_text()
            self.copy_btn.set_text("Copy results")
        self.copy_btn.set_enabled(states is not None)
        self.folder_btn.set_enabled(True)
        self.compare_btn.set_enabled(False)

    def fill_tweaks(self, states: dict | None, store: tweaks.Store) -> None:
        t = self.t
        page = self.page_tweaks.inner
        for child in page.winfo_children():
            child.destroy()
        self.queue_widgets = {}
        if tweaks.PRESETS and states is not None:
            self._presets_panel(page, states, store)
        if self.queue_on:
            self._queue_panel(page, states)
        if states is None:
            if sys.platform != "win32":
                self._tweak_banner(page, "info", "System tweaks work on Windows only.")
            return
        if self.tweak_error:
            self._tweak_banner(page, "error", self.tweak_error)
        pending = [tw.setting for tw in tweaks.CATALOG if states.get(tw.id) == tweaks.PENDING]
        if pending and not self.tweak_queue:
            self._tweak_banner(
                page, "warn", f"Restart Windows to finish switching {', '.join(pending)}."
            )
        running = self.tweak_queue is not None
        m = self.tweak_machine
        if m is not None and m.x3d_dual and self.x3d_status:
            self._x3d_panel(page)
        results, hw = testqueue.load_results(), self.hardware()
        for group in tweaks.GROUPS:
            items = [tw for tw in tweaks.CATALOG if tw.group == group]
            box = frame(page, t, "surface1", border="border")
            box.pack(fill="x", pady=(0, sp("md")))
            head = frame(box, t, "surface1")
            head.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("sm")))
            silk(head, t, group, bg="surface1").pack(side="left")
            on = sum(states.get(tw.id) == tweaks.ON for tw in items)
            tested = sum(tw.id in results for tw in items)
            count = f"{on} of {len(items)} on" + (f" · {tested} tested" if tested else "")
            label(head, t, count, font="mono_xs", fg="text3", bg="surface1").pack(side="right")
            for i, tw in enumerate(items):
                if i:
                    rule(box, t).pack(fill="x", padx=sp("md"))
                self._tweak_row(
                    box, tw, states.get(tw.id, tweaks.UNKNOWN), store, running,
                    results.get(tw.id), hw,
                )  # fmt: skip
            frame(box, t, "surface1", height=sp("sm")).pack()
        games = self.game_paths()
        if games:
            self._games_panel(page, games, states, store, running)
        if m is not None and m.build and m.build >= 22000:
            self._settings_panel(page)
        foot = frame(page, t)
        foot.pack(fill="x", pady=(0, sp("md")))
        if store.applied:
            restore = FlatButton(foot, t, "Restore all", self.restore_all_tweaks, "secondary")
            restore.set_enabled(not self.tweak_busy and not running)
            restore.pack(side="left", anchor="n", padx=(0, sp("md")))
        RichText(
            foot, t,
            "Before Frametrace changes a setting it saves what was there, and Restore writes "
            "exactly that back. If Frametrace won't start, run restore-tweaks.cmd as "
            "administrator: Open folder shows it.",
            fg="text3", mono_fg="text3", bg="background",
        ).pack(side="left", fill="x", expand=True)  # fmt: skip

    def _panel(self, page, title: str, count: str = ""):
        """A page panel: a silk title, a count on the right, rows under it."""
        t = self.t
        box = frame(page, t, "surface1", border="border")
        box.pack(fill="x", pady=(0, sp("md")))
        head = frame(box, t, "surface1")
        head.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("sm")))
        silk(head, t, title, bg="surface1").pack(side="left")
        if count:
            label(head, t, count, font="mono_xs", fg="text3", bg="surface1").pack(side="right")
        return box

    def _x3d_panel(self, page) -> None:
        """What AMD's driver needs to keep games on the V-Cache cores: read-only."""
        t = self.t
        checks = self.x3d_status or []
        held = sum(ok is True for ok, _ in checks)
        box = self._panel(page, "X3D check", f"{held} of {len(checks)} hold")
        self._note(
            box,
            "A two-CCD X3D CPU keeps games on its V-Cache cores only when these hold. "
            "Frametrace checks them; it doesn't change them here.",
        ).pack(fill="x", padx=sp("md"))
        for ok, words in checks:
            row = frame(box, t, "surface1")
            row.pack(fill="x", padx=sp("md"), pady=(sp("sm"), 0))
            level = "ok" if ok else ("warn" if ok is False else "idle")
            Lamp(row, t, level, bg="surface1").pack(
                side="left", anchor="n", pady=(mid(t, "body_sm", px(8)), 0)
            )
            self._note(row, words, fg="text1").pack(
                side="left", fill="x", expand=True, padx=(sp("sm"), 0)
            )
        frame(box, t, "surface1", height=sp("sm_plus")).pack()

    def _note(self, parent, words: str, fg="text2", mono="text1") -> RichText:
        """Wrapped words on a panel, its lines exactly (no spare line under a wrapped one)."""
        note = RichText(parent, self.t, words, fg=fg, mono_fg=mono, bg="surface1")
        note.configure(spacing2=0)
        return note

    def _games_panel(self, page, games, states: dict, store: tweaks.Store, running) -> None:
        """Per-game tweaks for the captured games: Windows keeps these per exe."""
        t = self.t
        box = self._panel(page, "Per game", f"{len(games)} game{'s' if len(games) != 1 else ''}")
        self._note(
            box,
            "Settings Windows keeps for one program, for the games you captured. Change one "
            "only for a game that needs it.",
        ).pack(fill="x", padx=sp("md"), pady=(0, sp("sm")))
        for name, path in games:
            rule(box, t).pack(fill="x", padx=sp("md"))
            head = frame(box, t, "surface1")
            head.pack(fill="x", padx=sp("md"), pady=(sp("sm"), 0))
            label(head, t, name, bg="surface1").pack(anchor="w")
            self._note(head, f"`{path}`", fg="text3", mono="text3").pack(fill="x")  # wraps
            for tw in tweaks.game_tweaks([path]):
                self._tweak_row(box, tw, states.get(tw.id, tweaks.UNKNOWN), store, running)
        frame(box, t, "surface1", height=sp("sm")).pack()

    def _settings_panel(self, page) -> None:
        """Settings Frametrace points to instead of switching: Windows keeps them in a form
        Frametrace can't put back exactly."""
        t = self.t
        box = self._panel(page, "In Windows Settings")
        row = frame(box, t, "surface1")
        row.pack(fill="x", padx=sp("md"), pady=(0, sp("sm_plus")))
        FlatButton(
            row, t, "Open Settings", lambda: self.open_settings("ms-settings:notifications"),
            "ghost", small=True,
        ).pack(side="right", anchor="n", padx=(sp("sm"), 0))  # fmt: skip
        self._note(
            row,
            "Do Not Disturb while you play: under Notifications, turn on Do Not Disturb "
            "automatically when playing a game. Alerts wait until you stop instead of going "
            "away for good. Windows stores this rule in a form Frametrace can't put back "
            "exactly, so it doesn't switch it.",
        ).pack(side="left", fill="x", expand=True)

    def open_settings(self, uri: str) -> None:
        if sys.platform == "win32":
            os.startfile(uri)  # a fixed ms-settings: page

    def _tweak_banner(self, parent, level: str, text: str) -> None:
        t = self.t
        box = frame(parent, t, "surface1", border="border")
        box.pack(fill="x", pady=(0, sp("md")))
        row = frame(box, t, "surface1")
        row.pack(fill="x", padx=sp("md"), pady=sp("sm_plus"))
        Lamp(row, t, level, bg="surface1").pack(
            side="left", anchor="n", pady=(mid(t, "body_sm", px(8)), 0)
        )
        RichText(row, t, text, fg="text1", bg="surface1").pack(
            side="left", fill="x", expand=True, padx=(sp("sm"), 0)
        )

    def _tweak_row(
        self,
        box,
        tw: tweaks.Tweak,
        st: str,
        store: tweaks.Store,
        running: bool,
        result: dict | None = None,
        hw: dict | None = None,
    ) -> None:
        """Tick (queue), switch, name and state, then what it changes and what it costs."""
        t = self.t
        r = frame(box, t, "surface1")
        r.pack(fill="x", padx=sp("md"), pady=sp("sm"))
        r.columnconfigure(2, weight=1)
        top = mid(t, "body_sm", px(18))
        if self.queue_on and not running:
            cell = frame(r, t, "surface1", width=px(16) + sp("sm_plus"), height=px(18))
            cell.grid(row=0, column=0, sticky="nw", pady=(top, 0))
            cell.pack_propagate(False)
            if self._testable(tw, st):
                var = tk.BooleanVar(value=tw.id in self.test_pick)
                Check(
                    cell, t, "", var, bg="surface1",
                    command=lambda v=var, i=tw.id: self.pick_tweak(i, v.get()),
                ).pack(side="left")  # fmt: skip
        applied = tw.id in store.applied
        gated = None if applied else tweaks.gate(tw, self.tweak_machine)
        can_flip = st != tweaks.MISSING and (st != tweaks.ON or applied or tw.off_known)
        if gated:  # no switch; an empty cell of its size keeps the names in line
            cell = frame(r, t, "surface1", width=px(34) + 2, height=px(18) + 2)  # ring: 1 px
            cell.grid(row=0, column=1, sticky="nw", padx=(0, sp("sm_plus")), pady=(top, 0))
        else:
            sw = Switch(
                r, t, on=st == tweaks.ON, command=lambda w=tw: self.flip_tweak(w),
                bg="surface1", enabled=can_flip and not running and not self.tweak_busy,
            )  # fmt: skip
            sw.grid(row=0, column=1, sticky="nw", padx=(0, sp("sm_plus")), pady=(top, 0))
        text = frame(r, t, "surface1")
        text.grid(row=0, column=2, sticky="ew")
        line = frame(text, t, "surface1")
        line.pack(fill="x")
        label(line, t, tw.name, bg="surface1").pack(side="left")
        word = "not for this PC" if gated else {
            tweaks.CUSTOM: "custom", tweaks.PENDING: "restart pending",
            tweaks.UNKNOWN: "unknown", tweaks.MISSING: "not on this PC",
        }.get(st)  # fmt: skip
        if word:
            label(line, t, word, font="mono_xs", fg="text3", bg="surface1").pack(
                side="left", padx=(sp("sm"), 0)
            )
        if applied and not running:  # beside the row, so the title line keeps its height
            FlatButton(
                r, t, "Restore", lambda w=tw: self.restore_tweak(w), "ghost", small=True
            ).grid(row=0, column=3, sticky="ne", padx=(sp("sm"), 0))
        tags = ([] if tw.documented else ["Undocumented"]) + (["Restart"] if tw.restart else [])
        for tag in tags:
            silk(line, t, tag, bg="surface1").pack(side="right", padx=(sp("sm"), 0))
        extra = f"Guides say: {tw.claim}" + (f" {tw.note}" if tw.note else "")
        lines = [(tw.does, "text2", "text1", True)]  # (words, colour, numbers, gap above)
        if gated:  # why there is no switch, under what it would change
            lines.append((gated, "text2", "text1", False))
        lines.append((extra, "text3", "text3", False))
        if result:  # what Frametrace measured on this PC
            lines.append((testqueue.tested_line(result, hw or {}), "text2", "text1", True))
        for words, fg, mono, gap in lines:
            note = RichText(text, t, words, fg=fg, mono_fg=mono)
            note.configure(spacing2=0)  # a two-line note fits its lines exactly, no spare one
            note.pack(fill="x", pady=(sp("2xs") if gap else 0, 0))

    def _presets_panel(self, page, states: dict, store: tweaks.Store) -> None:
        """Presets: tweaks that measured better together for a goal, applied in one go."""
        t = self.t
        box = frame(page, t, "surface1", border="border")
        box.pack(fill="x", pady=(0, sp("md")))
        head = frame(box, t, "surface1")
        head.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("sm")))
        silk(head, t, "Presets", bg="surface1").pack(side="left")
        busy = bool(self.tweak_busy or self.tweak_queue)
        for i, preset in enumerate(tweaks.PRESETS):
            if i:
                rule(box, t).pack(fill="x", padx=sp("md"))
            r = frame(box, t, "surface1")
            r.pack(fill="x", padx=sp("md"), pady=sp("sm"))
            r.columnconfigure(0, weight=1)
            text = frame(r, t, "surface1")
            text.grid(row=0, column=0, sticky="ew")
            line = frame(text, t, "surface1")
            line.pack(fill="x")
            label(line, t, preset.name, bg="surface1").pack(side="left")
            st = tweaks.preset_state(preset, states)
            if st != tweaks.OFF:
                word = "on" if st == tweaks.ON else "partly on"
                label(line, t, word, font="mono_xs", fg="text3", bg="surface1").pack(
                    side="left", padx=(sp("sm"), 0)
                )
            if preset.goal:
                silk(line, t, goals.get(preset.goal).label, bg="surface1").pack(
                    side="right", padx=(sp("sm"), 0)
                )
            names = ", ".join(tweaks.get(tid).name for tid in preset.tweaks if tid in tweaks.BY_ID)
            for j, (words, fg) in enumerate(((names, "text2"), (preset.measured, "text3"))):
                note = RichText(text, t, words, fg=fg, mono_fg="text1" if j == 0 else fg)
                note.configure(spacing2=0)
                note.pack(fill="x", pady=(sp("2xs") if j == 0 else 0, 0))
            buttons = frame(r, t, "surface1")
            buttons.grid(row=0, column=1, sticky="ne", padx=(sp("md"), 0))
            apply = FlatButton(
                buttons, t, "Apply", lambda p=preset: self.apply_preset(p), "secondary", small=True
            )
            ok = tweaks.preset_switch(preset, states, self.tweak_machine)
            apply.set_enabled(not busy and bool(ok))
            apply.pack(side="left")
            if tweaks.preset_restore(preset, store):
                back = FlatButton(
                    buttons, t, "Restore", lambda p=preset: self.restore_preset(p), "ghost",
                    small=True,
                )  # fmt: skip
                back.set_enabled(not busy)
                back.pack(side="left", padx=(sp("xs"), 0))
        frame(box, t, "surface1", height=sp("sm")).pack()

    def _queue_panel(self, page, states: dict | None) -> None:
        """The test queue: how it works and Start, or where it is and what to do now."""
        t = self.t
        q = self.tweak_queue
        box = frame(page, t, "surface1", border="border")
        box.pack(fill="x", pady=(0, sp("md")))
        inner = frame(box, t, "surface1")
        inner.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("md")))
        head = frame(inner, t, "surface1")
        head.pack(fill="x", pady=(0, sp("sm")))
        silk(head, t, "Test queue", bg="surface1").pack(side="left")
        if q is None:
            quick = self.queue_mode_var.get() == testqueue.QUICK
            how = (
                "Tick the tweaks to test, then start. Frametrace runs its own system test "
                "(timers, wake-up delay, a steady frame loop; no game) on a baseline, switches "
                "each tweak in turn and tests it, puts it back, and tests the baseline again "
                "at the end. Leave the PC alone while it runs. Use 5 runs: with fewer, chance "
                "alone can make a tweak look better."
                if quick
                else "Tick the tweaks to test, then start. Frametrace records a baseline, "
                "switches each tweak in turn while you record your benchmark, puts it back, "
                "and records the baseline again at the end. Every tweak lands under one "
                "baseline, ranked for your goal."
            )
            RichText(inner, t, how, bg="surface1").pack(fill="x")
            row = frame(inner, t, "surface1")
            row.pack(fill="x", pady=(sp("md"), 0))
            silk(row, t, "Test with", bg="surface1").pack(side="left", padx=(0, sp("sm")))
            Segmented(
                row, t, [("Quick test", testqueue.QUICK), ("Benchmark", testqueue.BENCH)],
                self.queue_mode_var, self.render_main,
            ).pack(side="left")  # fmt: skip
            silk(row, t, "Runs each", bg="surface1").pack(side="left", padx=(sp("lg"), sp("sm")))
            Segmented(
                row, t, [(str(n), n) for n in testqueue.RUN_CHOICES], self.queue_runs_var
            ).pack(side="left")
            if not quick:
                silk(row, t, "Benchmark", bg="surface1").pack(
                    side="left", padx=(sp("lg"), sp("sm"))
                )
                bench = self.benchmark_var.get().strip()
                label(
                    row, t, bench or "set one in the rail", font="body_sm",
                    fg="text1" if bench else "text3", bg="surface1",
                ).pack(side="left")  # fmt: skip
            start = FlatButton(row, t, "Start queue", self.start_queue, "secondary")
            start.pack(side="right")
            count = label(row, t, "", font="mono_xs", fg="text3", bg="surface1")
            count.pack(side="right", padx=(0, sp("md")))
            self.queue_widgets = {"start": start, "count": count}
            self._paint_queue_start()
            picks = frame(inner, t, "surface1")
            picks.pack(fill="x", pady=(sp("sm"), 0))
            FlatButton(picks, t, "Tick all", lambda: self.pick_all(True), "ghost", small=True).pack(
                side="left"
            )
            FlatButton(picks, t, "Clear", lambda: self.pick_all(False), "ghost", small=True).pack(
                side="left", padx=(sp("xs"), 0)
            )
            if sys.platform == "win32" and not presentmon.is_admin():
                note = frame(inner, t, "surface1")
                note.pack(fill="x", pady=(sp("sm"), 0))
                RichText(
                    note, t,
                    "Windows asks for administrator rights at each switch. Run Frametrace "
                    "as administrator to answer once.",
                    fg="text3", mono_fg="text3", bg="surface1",
                ).pack(side="left", fill="x", expand=True)  # fmt: skip
                FlatButton(
                    note, t, "Run as administrator", self.restart_as_admin, "ghost", small=True
                ).pack(side="right")
            return

        done, total = q.counts()
        label(head, t, f"run {done} of {total}", font="mono_xs", fg="text3", bg="surface1").pack(
            side="right"
        )
        action, arg = q.todo(states or {}) if states is not None else (None, None)
        if self.tweak_busy:
            say, level = self.tweak_busy, "info"
        elif self.queue_paused:
            say, level = f"The queue is waiting: {self.tweak_error or 'a switch failed'}", "error"
        elif action is None:
            say, level = "Reading this PC's settings…", "info"
        else:
            say = q.instruction(action, arg, self.hotkey_var.get())
            level = {
                testqueue.DONE: "ok", testqueue.RESTART: "warn", testqueue.FIX: "warn",
            }.get(action, "info")  # fmt: skip
        now = frame(inner, t, "surface1")
        now.pack(fill="x")
        Lamp(now, t, level, bg="surface1").pack(
            side="left", anchor="n", pady=(mid(t, "body_sm", px(8)), 0)
        )
        RichText(now, t, say, fg="text1", bg="surface1").pack(
            side="left", fill="x", expand=True, padx=(sp("sm"), 0)
        )
        if self.queue_note:
            RichText(inner, t, self.queue_note, fg="text3", mono_fg="text3", bg="surface1").pack(
                fill="x", pady=(sp("xs"), 0)
            )
        if action == testqueue.DONE and q.quick:
            self._quick_results(inner, q)
            return
        steps = frame(inner, t, "surface1")
        steps.pack(fill="x", pady=(sp("md"), 0))
        steps.columnconfigure(1, weight=1)
        for i, step in enumerate(q.steps):
            lamp = "ok" if i < q.at else "info" if i == q.at else "idle"
            Lamp(steps, t, lamp, bg="surface1").grid(row=i, column=0, sticky="w")
            label(
                steps, t, q.label(step), fg="text1" if i == q.at else "text2", bg="surface1"
            ).grid(row=i, column=1, sticky="w", padx=(sp("sm"), 0), pady=sp("2xs"))
            label(
                steps, t, f"{q.done(step)}/{q.runs}", font="mono_xs", fg="text3", bg="surface1"
            ).grid(row=i, column=2, sticky="e")
        for tid, why in q.skipped.items():
            RichText(
                inner, t, f"Not tested: {tweaks.get(tid).setting}, {why}.",
                fg="text3", mono_fg="text3", bg="surface1",
            ).pack(fill="x", pady=(sp("xs"), 0))  # fmt: skip
        buttons = frame(inner, t, "surface1")
        buttons.pack(fill="x", pady=(sp("md"), 0))
        if action == testqueue.DONE:
            FlatButton(buttons, t, "Open results", self.queue_results, "secondary").pack(
                side="left"
            )
            FlatButton(buttons, t, "Close", self.close_queue, "ghost").pack(
                side="left", padx=(sp("sm"), 0)
            )
            return
        first = None
        if self.queue_paused and not self.tweak_busy:
            first = FlatButton(buttons, t, "Retry", self.retry_queue, "secondary")
        elif action == testqueue.RESTART and sys.platform == "win32":
            first = FlatButton(buttons, t, "Restart now", self.restart_windows, "secondary")
        if first is not None:
            first.pack(side="left")
        stop = FlatButton(buttons, t, "Stop queue", self.stop_queue, "ghost")
        stop.set_enabled(not self.tweak_busy)
        stop.pack(side="left", padx=(sp("sm"), 0) if first is not None else 0)

    def _quick_results(self, inner, q: testqueue.Queue) -> None:
        """A finished quick queue: each tweak against the baseline, what moved and how far."""
        t = self.t
        table = frame(inner, t, "surface1")
        table.pack(fill="x", pady=(sp("md"), 0))
        table.columnconfigure(1, weight=1)
        for i, (step, rows) in enumerate(q.results()):
            moved = [r for r in rows if r.verdict != "same"]
            lamp = (
                "idle" if not moved
                else "ok" if all(r.verdict == "better" for r in moved)
                else "error" if all(r.verdict == "worse" for r in moved)
                else "warn"
            )  # fmt: skip
            Lamp(table, t, lamp, bg="surface1").grid(
                row=i, column=0, sticky="nw", pady=(mid(t, "body_sm", px(8)) + sp("2xs"), 0)
            )
            cell = frame(table, t, "surface1")
            cell.grid(row=i, column=1, sticky="ew", padx=(sp("sm"), 0), pady=sp("2xs"))
            label(cell, t, q.label(step), bg="surface1").pack(anchor="w")
            line = RichText(
                cell, t, systest.summary_line(rows), fg="text2" if moved else "text3",
                mono_fg="text1" if moved else "text3", bg="surface1",
            )  # fmt: skip
            line.configure(spacing2=0)
            line.pack(fill="x")
        moved = q.drift()
        drift = (
            f"Drift: the last baseline differed from the first in {', '.join(moved)}. Treat "
            "small results with care."
            if moved
            else "No drift: the last baseline matched the first. Better or worse means every "
            "tweak run beat, or lost to, every baseline run."
        )
        RichText(inner, t, drift, fg="text3", mono_fg="text3", bg="surface1").pack(
            fill="x", pady=(sp("sm"), 0)
        )
        for tid, why in q.skipped.items():
            RichText(
                inner, t, f"Not tested: {tweaks.get(tid).setting}, {why}.",
                fg="text3", mono_fg="text3", bg="surface1",
            ).pack(fill="x", pady=(sp("xs"), 0))  # fmt: skip
        buttons = frame(inner, t, "surface1")
        buttons.pack(fill="x", pady=(sp("md"), 0))
        FlatButton(
            buttons, t, "Copy results",
            lambda: self.copy_shown(note="Results copied to the clipboard."), "secondary",
        ).pack(side="left")  # fmt: skip
        if q.saved_to:
            FlatButton(buttons, t, "Open folder", self.open_quick_results, "ghost").pack(
                side="left", padx=(sp("sm"), 0)
            )
        FlatButton(buttons, t, "Close", self.close_queue, "ghost").pack(
            side="left", padx=(sp("sm"), 0)
        )

    # --- a baseline's page: every row bound to it, against it ---------------------------------

    def render_layer(self) -> None:
        """A baseline's page in the main column: no tabs, one page, like a game's profile."""
        h, layer = self.layer_for(self.profile_key)
        goal, target = self.goal_and_target()
        ls = feed.layer_summary(h, layer, goal, target)
        base = layer.base
        n = len(layer.setups)
        times = sorted(
            r["capture"].get("started") for s in layer.rows for _, r in s.runs
            if r["capture"].get("started")
        )  # fmt: skip
        when = ""
        if times:
            a, b = summary.when(times[0]), summary.when(times[-1])
            when = a if a == b else f"{a} – {b[-5:] if a[:-5] == b[:-5] else b}"
        sub = " · ".join(
            x
            for x in (
                "Baseline",
                summary.benchmark(base.result),
                f"{n} change{'s' if n != 1 else ''}",
                f"{layer.runs} run{'s' if layer.runs != 1 else ''}",
                when,
                goal.label,
            )
            if x
        )
        self._header(summary.initials(summary.name(base.result)), base.name, sub, [])
        self.tabs.pack_forget()
        for page in (
            self.page_summary, self.page_text, self.page_game, self.page_system,
            self.page_compare, self.page_tweaks, self.page_market,
        ):  # fmt: skip
            page.pack_forget()
        self.fill_layer(ls)
        self.page_profile.pack(fill="both", expand=True)
        self.shown = "Baseline"
        self.shown_text = feed.layer_text(ls)
        self.copy_btn.set_text("Copy baseline")
        self.copy_btn.set_enabled(True)
        self.folder_btn.set_enabled(False)
        self.compare_btn.set_enabled(False)

    def fill_layer(self, ls: feed.LayerSummary) -> None:
        """The verdict of the session with the baseline's own numbers, then every bound row
        against the baseline, best first for the goal: its numbers, a diverging bar, the change
        and a lamp, and what it changed from the baseline. A row opens on click."""
        t = self.t
        page = self.page_profile.inner
        for child in page.winfo_children():
            child.destroy()
        base = ls.layer.base

        # verdict, and the reference it's measured against
        v = frame(page, t, "surface1", border="border")
        v.pack(fill="x", pady=(0, sp("md")))
        head, sentence = feed.layer_verdict(ls)
        top = frame(v, t, "surface1")
        top.pack(fill="x", padx=sp("md"), pady=(sp("md"), sp("xs")))
        self._rich(top, head, "heading", "readout", "text1", "text1").pack(anchor="w")
        RichText(v, t, sentence, font="body_sm", mono="mono_sm").pack(
            fill="x", padx=sp("md"), pady=(0, sp("md"))
        )
        ref = frame(v, t, "surface1")
        ref.pack(fill="x", padx=sp("md"), pady=(0, sp("md")))
        swatch(ref, t, "ref").pack(side="left", padx=(0, sp("sm")))
        silk(ref, t, "Baseline", bg="surface1").pack(side="left", padx=(0, sp("md")))
        for m, val in zip(ls.metrics, ls.base_values, strict=True):
            num, unit = feed.metric_text(m, val)
            silk(ref, t, feed.METRIC_SHORT.get(m, m), bg="surface1", fg="text3").pack(
                side="left", padx=(0, sp("sm"))
            )
            label(ref, t, num, font="mono_sm", bg="surface1").pack(side="left")
            label(ref, t, (" " if unit != "%" else "") + unit, font="mono_xs", fg="text3",
                  bg="surface1").pack(side="left", padx=(0, sp("lg")))  # fmt: skip
        runs = len(base.used_runs)
        label(ref, t, f"{runs} run{'s' if runs != 1 else ''}", font="mono_xs", fg="text3",
              bg="surface1").pack(side="right")  # fmt: skip
        if not ls.rows:
            return

        # the ranking: every bound row against the baseline, in one grid with its header so the
        # columns line up whatever a name holds. Wide, one line a row: the name and the bar share
        # what the number columns leave (the bar a third, 64-320 px: a ±25% scale needs no
        # more); narrow, two lines a row: the name, then its numbers with the change and lamp
        p = frame(page, t, "surface1", border="border")
        p.pack(fill="x", pady=(0, sp("md")))
        ph = frame(p, t, "surface1")
        ph.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("sm")))
        silk(ph, t, "Against the baseline", bg="surface1").pack(side="left")
        if ls.decides:
            label(ph, t, f"by {ls.decides.lower()} · best first", font="mono_xs", fg="text3",
                  bg="surface1").pack(side="right")  # fmt: skip
        avail = self.page_profile.winfo_width()
        if avail <= 1:  # not drawn yet: the window less the rail and the gutters
            avail = self.root.winfo_width() - self.rail_w - px(60)
        wide = self._layer_wide(ls, avail)
        self._layer_view = (ls, wide)
        gap = sp("sm_plus")
        fixed = [px(44)] + [px(84)] * len(ls.metrics)  # runs, then each metric
        tail = [px(72) + gap, px(92) + gap]  # the change, the lamp and word
        k = len(fixed) + 1  # the bar's column (wide)
        cols = k + 3 if wide else 3

        def widths(total: int) -> tuple[int, int]:
            spare = total - sum(fixed) - sum(tail) - gap
            bar = max(px(64), min(px(320), spare // 3))
            return max(px(160), spare - bar), bar

        def wrap_at(total: int) -> int:
            return max(px(80), (widths(total)[0] if wide else total) - gap)

        table = frame(p, t, "surface1")
        table.pack(fill="x", padx=sp("md"))
        table.columnconfigure(0, weight=1)
        if wide:
            for i, w in enumerate(fixed, start=1):
                table.columnconfigure(i, minsize=w)
        table.columnconfigure(cols - 2, minsize=tail[0])
        table.columnconfigure(cols - 1, minsize=tail[1])
        wraps: list[tk.Label] = []  # the names and their changes wrap to the column
        first = wrap_at(avail - px(34))

        def size(e) -> None:
            if e.width <= 1:
                return
            if wide:
                name_w, bar_w = widths(e.width)
                table.columnconfigure(0, minsize=name_w)
                table.columnconfigure(k, minsize=bar_w + gap)
            for w in wraps:
                w.configure(wraplength=wrap_at(e.width))

        table.bind("<Configure>", size, add="+")
        if wide:
            name_w, bar_w = widths(avail - px(34))
            table.columnconfigure(0, minsize=name_w)
            table.columnconfigure(k, minsize=bar_w + gap)
            heads = ["Setup", "Runs", *(feed.METRIC_SHORT.get(m, m) for m in ls.metrics)]
            for i, name in enumerate(heads):
                silk(table, t, name, bg="surface1", fg="text3").grid(
                    row=0, column=i, sticky="w" if i == 0 else "e", pady=(0, sp("sm"))
                )
            silk(table, t, "Vs baseline", bg="surface1", fg="text3").grid(
                row=0, column=k, columnspan=3, sticky="w", padx=(gap, 0), pady=(0, sp("sm"))
            )
        at = [1 if wide else 0]  # the next grid row

        def rule_row() -> None:
            rule(table, t).grid(row=at[0], column=0, columnspan=cols, sticky="ew")
            at[0] += 1

        rule_row()

        def add(s: feed.Setup, values, row: feed.LayerRow | None) -> None:
            r, lines = at[0], 1 if wide else 2
            at[0] += lines
            back = frame(table, t, "surface1")  # the row's ground, for hover
            back.grid(row=r, column=0, rowspan=lines, columnspan=cols, sticky="nsew")
            back.lower()
            cells: list[tk.Widget] = [back]
            bars: list[DeltaBar] = []
            name = frame(table, t, "surface1")
            name.grid(row=r, column=0, columnspan=1 if wide else cols, sticky="ew",
                      pady=sp("sm") if wide else (sp("sm"), sp("xs")))  # fmt: skip
            font = "body_sm" if s.kind in feed.TYPED else "mono_sm"
            fg = "text2" if row is None else "text1" if s.kind in feed.NAMED else "text2"
            title = label(name, t, s.name, font=font, fg=fg, bg="surface1", anchor="w",
                          justify="left", wraplength=first)  # fmt: skip
            title.pack(fill="x")
            cells += [name, title]
            wraps.append(title)
            if row is not None:  # what it changed from the baseline, when the name hides some
                more = ""
                if len(row.changes) > 1 or (row.changes and s.kind in feed.TYPED):
                    more = " · ".join(row.changes)
                elif not row.changes:
                    more = "same settings as the baseline"
                if more:
                    cells.append(label(name, t, more, font="mono_xs", fg="text3", bg="surface1",
                                       anchor="w", justify="left", wraplength=first))  # fmt: skip
                    cells[-1].pack(fill="x", pady=(sp("2xs"), 0))
                    wraps.append(cells[-1])
            runs = str(len(s.used_runs))
            nums = [feed.metric_text(m, v)[0] for m, v in zip(ls.metrics, values, strict=True)]
            tone = "text2" if row is None else "text1"
            if wide:
                cells.append(label(table, t, runs, font="mono_sm", fg="text3", bg="surface1"))
                cells[-1].grid(row=r, column=1, sticky="ne", pady=sp("sm"))
                for i, num in enumerate(nums, start=2):
                    cells.append(label(table, t, num, font="mono_sm", fg=tone, bg="surface1"))
                    cells[-1].grid(row=r, column=i, sticky="ne", pady=sp("sm"))
                where = {"bar": (r, k), "change": (r, k + 1), "status": (r, k + 2)}
                pad = sp("sm")
            else:  # the numbers on a line of their own, each with its silk label
                line = frame(table, t, "surface1")
                line.grid(row=r + 1, column=0, sticky="w", pady=(0, sp("sm")))
                cells.append(line)
                pairs = [("Runs", runs), *((feed.METRIC_SHORT.get(m, m), n)
                                           for m, n in zip(ls.metrics, nums, strict=True))]  # fmt: skip
                for i, (key, num) in enumerate(pairs):
                    cells.append(silk(line, t, key, bg="surface1", fg="text3"))
                    cells[-1].pack(side="left", padx=(0 if i == 0 else sp("md"), sp("sm")))
                    cells.append(label(line, t, num, font="mono_sm", fg=tone, bg="surface1"))
                    cells[-1].pack(side="left")
                where = {"change": (r + 1, 1), "status": (r + 1, 2)}
                pad = (0, sp("sm"))
            status = frame(table, t, "surface1")
            sr, sc = where["status"]
            status.grid(row=sr, column=sc, sticky="nw", pady=pad, padx=(gap, 0))
            cells.append(status)
            if row is None:
                swatch(status, t, "ref").pack(side="left", padx=(0, sp("sm")))
                cells.append(silk(status, t, "Base", bg="surface1", fg="text3"))
                cells[-1].pack(side="left")
            else:
                level, word = {
                    "better": ("ok", "Better"), "worse": ("warn", "Worse"),
                    "same": ("idle", "Same"),
                }.get(row.status, ("idle", "n/a"))  # fmt: skip
                if wide:  # asks for little: the column gives it its width
                    bar = DeltaBar(table, t, row.change, row.status, width=48,
                                   span=1.0 if row.absolute else 25.0)  # fmt: skip
                    br, bc = where["bar"]
                    bar.grid(
                        row=br,
                        column=bc,
                        sticky="new",
                        padx=(gap, 0),
                        pady=pad + mid(t, "mono_sm", px(10)),
                    )
                    bars.append(bar)
                loud = row.status in ("better", "worse")
                cells.append(label(table, t, row.change_text, font="mono_sm", bg="surface1",
                                   fg="text1" if loud else "text3"))  # fmt: skip
                cr, cc = where["change"]
                cells[-1].grid(row=cr, column=cc, sticky="ne", pady=pad, padx=(gap, 0))
                Lamp(status, t, level).pack(side="left", padx=(0, sp("sm")), pady=(0, 0))
                cells.append(silk(status, t, word, bg="surface1",
                                  fg="text1" if loud else "text3"))  # fmt: skip
                cells[-1].pack(side="left")

            # text3 falls under 4.5:1 on surface2: a hovered row lifts it to text2 (S1-02)
            soft = [w for w in cells if isinstance(w, tk.Label)
                    and str(w.cget("fg")).lower() == t.c["text3"].lower()]  # fmt: skip

            def paint(hover: bool, cells=cells, bars=bars, soft=soft) -> None:
                key = "surface2" if hover else "surface1"
                for w in cells:
                    w.configure(bg=t.c[key])
                for w in soft:
                    w.configure(fg=t.c["text2" if hover else "text3"])
                for bar in bars:
                    bar.set_bg(key)

            for w in [*cells, *bars]:
                w.bind("<Enter>", lambda _e: paint(True), add="+")
                w.bind("<Leave>", lambda _e: paint(False), add="+")
                w.bind("<Button-1>", lambda _e, k=s.key: self.select(k, add=False))
                w.configure(cursor="hand2")

        add(base, ls.base_values, None)
        rule_row()
        for row in ls.rows:
            add(row.setup, row.values, row)
        frame(p, t, "surface1", height=sp("sm")).pack()
        self.page_profile.to_top()

    def _relayout_layer(self, _e=None) -> None:
        """Redraw a baseline's page when the window crosses the wide/narrow width."""
        view = getattr(self, "_layer_view", None)
        if not view or self.shown != "Baseline":
            return
        width = self.page_profile.winfo_width()
        if width > 1 and self._layer_wide(view[0], width) != view[1]:
            self.fill_layer(view[0])

    @staticmethod
    def _layer_wide(ls: feed.LayerSummary, width: int) -> bool:
        """One line a row from 720 px of page, 84 px more for each metric past two."""
        return width >= px(LAYER_WIDE + 84 * max(0, len(ls.metrics) - 2))

    # --- the game profile and a stack's runs ---------------------------------------------------

    def render_profile(self) -> None:
        """A heading's profile in the main column: no tabs, one page."""
        h = self.heading_for(self.profile_key)
        goal, target = self.goal_and_target()
        prof = feed.profile(h, goal, target, (self.settings.get("chosen") or {}).get(h.key))
        n, runs = len(h.setups), h.runs
        sub = (
            f"{'Group' if h.custom else 'Game'} profile · {n} setup{'s' if n != 1 else ''}"
            f" · {runs} run{'s' if runs != 1 else ''} · {goal.label}"
        )
        self._header(summary.initials(h.title), h.title, sub, [])
        self.tabs.pack_forget()
        for page in (
            self.page_summary, self.page_text, self.page_game, self.page_system,
            self.page_compare, self.page_tweaks, self.page_market,
        ):  # fmt: skip
            page.pack_forget()
        self.fill_profile(prof)
        self.page_profile.pack(fill="both", expand=True)
        self.shown = "Profile"
        self.shown_text = feed.profile_text(prof)
        self.copy_btn.set_text("Copy profile")
        self.copy_btn.set_enabled(True)
        self.folder_btn.set_enabled(False)
        self.compare_btn.set_enabled(False)

    def fill_profile(self, prof: feed.Profile) -> None:
        t = self.t
        page = self.page_profile.inner
        for child in page.winfo_children():
            child.destroy()
        h, best, goal = prof.heading, prof.best, prof.goal
        if not h.custom:
            for inst in self.extensions_for(h):
                self._ext_panel(page, inst)
        if best is None:
            return

        # the setup to play with
        box = frame(page, t, "surface1", border="border")
        box.pack(fill="x", pady=(0, sp("md")))
        head = frame(box, t, "surface1")
        head.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("sm")))
        silk(head, t, "Your settings" if prof.chosen else "Best measured", bg="surface1").pack(
            side="left"
        )
        used = len(best.used_runs)
        label(
            head, t, f"{used} run{'s' if used != 1 else ''}", font="mono_xs", fg="text3",
            bg="surface1",
        ).pack(side="right")  # fmt: skip
        body = frame(box, t, "surface1")
        body.pack(fill="x", padx=sp("md"), pady=(0, sp("md")))
        mono = best.kind not in feed.TYPED
        label(
            body, t, best.name, font="mono" if mono else "subheading", bg="surface1", anchor="w"
        ).pack(fill="x")
        nums = frame(body, t, "surface1")
        nums.pack(fill="x", pady=(sp("sm"), sp("sm")))
        if h.metric:
            num, unit = feed.metric_text(h.metric, best.value)
            silk(nums, t, feed.METRIC_SHORT.get(h.metric, h.metric), bg="surface1").pack(
                side="left",
                anchor="s",
                pady=(0, baseline_gap(t, "readout", "label")),
                padx=(0, sp("sm")),
            )
            label(nums, t, num, font="readout", bg="surface1").pack(side="left", anchor="s")
            label(nums, t, " " + unit, font="mono_xs", fg="text3", bg="surface1").pack(
                side="left", anchor="s", pady=(0, baseline_gap(t, "readout", "mono_xs"))
            )
        if prof.best_status not in ("base", "na"):
            level = {"better": "ok", "worse": "warn"}.get(prof.best_status, "idle")
            vs = frame(nums, t, "surface1")
            vs.pack(
                side="left",
                anchor="s",
                padx=(sp("md"), 0),
                pady=(0, baseline_gap(t, "readout", "mono_sm")),
            )
            Lamp(vs, t, level).pack(side="left", padx=(0, sp("sm")))
            label(vs, t, prof.best_change, font="mono_sm", fg="text1", bg="surface1").pack(
                side="left"
            )
            label(vs, t, "  vs the base", font="caption", fg="text3", bg="surface1").pack(
                side="left"
            )
        if prof.chosen:
            why = (
                "You chose this setup. To change it, right-click another row in the list and"
                " pick Use as my settings."
            )
        elif best is h.base:
            why = (
                f"Nothing you tested beat the base for {goal.phrase} yet. Change one setting,"
                " capture the same scene again, and the best setup shows up here."
            )
        else:
            why = (
                f"The setup that beats the base by the most for {goal.phrase}. Visual cost isn't"
                " measured: if it looks worse than you accept, right-click another row and"
                " pick Use as my settings."
            )
        RichText(body, t, why, fg="text2", bg="surface1").pack(fill="x")

        keyw = px(24) + max(
            [t.fonts["mono_sm"].measure(k) for k, _ in prof.settings]
            + [t.fonts["mono_sm"].measure(k) for k, _, _ in prof.differs or []]
            + [px(120)]
        )
        if best is not h.base:
            if prof.differs is None:
                why = "In-game settings aren't read for this game: the name says what changed."
                rows = [("", why)]
            elif not prof.differs:
                why = "Same in-game settings as the base: the difference is the system or display."
                rows = [("", why)]
            else:
                rows = [(k, f"{a} → {b}") for k, a, b in prof.differs]
            self._section_box(
                page, "Changes from the base", rows, keyw, mono=True, note=h.base.name
            )

        # each tested change, from the setup before
        p = frame(page, t, "surface1", border="border")
        p.pack(fill="x", pady=(0, sp("md")))
        ph = frame(p, t, "surface1")
        ph.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("sm")))
        silk(ph, t, "Changes tested", bg="surface1").pack(side="left")
        label(
            ph,
            t,
            "against its baseline or the setup before",
            font="mono_xs",
            fg="text3",
            bg="surface1",
        ).pack(side="right")
        if not prof.tested:
            RichText(
                p, t,
                "Change one setting at a time and capture the same scene again: each change"
                " and what it did on this PC shows up here.",
                fg="text3", bg="surface1",
            ).pack(fill="x", padx=sp("md"), pady=(0, sp("md")))  # fmt: skip
        grid = frame(p, t, "surface1")
        grid.pack(fill="x", padx=sp("md"), pady=(0, sp("sm")))
        grid.columnconfigure(1, weight=1)
        for i, tc in enumerate(prof.tested):
            level = {"better": "ok", "worse": "warn"}.get(tc.status, "idle")
            fg = "text3" if tc.status not in ("better", "worse") else "text2"
            Lamp(grid, t, level).grid(
                row=i, column=0, sticky="w", padx=(0, sp("sm")), pady=mid(t, "body_sm", px(8))
            )
            font = "body_sm" if tc.kind in feed.TYPED else "mono_sm"
            label(grid, t, tc.name, font=font, bg="surface1", anchor="w").grid(
                row=i, column=1, sticky="ew"
            )
            label(grid, t, tc.change, font="mono_sm", fg=fg, bg="surface1", anchor="e").grid(
                row=i, column=2, sticky="e", padx=(sp("sm_plus"), 0)
            )
            label(
                grid, t, f"×{tc.runs[0]} → ×{tc.runs[1]}", font="mono_xs", fg="text3",
                bg="surface1", anchor="e",
            ).grid(row=i, column=3, sticky="e", padx=(sp("md"), 0))  # fmt: skip

        if prof.settings:
            self._section_box(
                page, "In-game settings of this setup", list(prof.settings), keyw, mono=True,
                note=f"{len(prof.settings)} read",
            )  # fmt: skip
        notes = []
        if prof.left_out:
            notes.append(
                f"{prof.left_out} run{'s were' if prof.left_out != 1 else ' was'} left out of"
                " the combined numbers: far from the other runs of the same setup."
            )
        if prof.others:
            notes.append(
                f"{prof.others} setup{'s are' if prof.others != 1 else ' is'} another kind of run"
                " (another length or display), measured against its own base and not part of"
                " this profile."
            )
        for n in notes:
            RichText(page, t, n, font="caption", fg="text3", bg="background").pack(
                fill="x", pady=(sp("2xs"), 0)
            )
        self.page_profile.to_top()

    def _fill_runs(self) -> None:
        """A bundle's runs on the Summary page: which count, and each one's numbers."""
        t = self.t
        p = self.runs_panel
        for child in p.winfo_children():
            child.destroy()
        s = self.setup_for(self.selected[-1]) if self.selected else None
        if not s or s.count < 2:
            p.pack_forget()
            return
        head = frame(p, t, "surface1")
        head.pack(fill="x", padx=sp("md"), pady=(sp("sm_plus"), sp("sm")))
        silk(head, t, "Runs", bg="surface1").pack(side="left")
        used = len(s.used_runs)
        note = (
            f"mean of {used} · {s.count - used} left out" if used < s.count else f"mean of {used}"
        )
        label(head, t, note, font="mono_xs", fg="text3", bg="surface1").pack(side="right")
        # a table across the panel: text columns left, numbers right, status last (lamp + word)
        grid = frame(p, t, "surface1")
        grid.pack(fill="x", padx=sp("md"), pady=(0, sp("sm")))
        cols = ("Started", "Length", "Average", "1% low", "Hitches", "")
        for c, name in enumerate(cols):
            grid.columnconfigure(c, weight=2 if c == 0 else 1 if c < 5 else 0)
            if name:
                silk(grid, t, name, bg="surface1", fg="text3").grid(
                    row=0, column=c, sticky="w" if c == 0 else "e", pady=(0, sp("sm")),
                    padx=(0, sp("lg") if c == 4 else 0),
                )  # fmt: skip
        rule(grid, t).grid(row=1, column=0, columnspan=len(cols), sticky="ew", pady=(0, sp("2xs")))
        for i, ((folder, r), ok) in enumerate(zip(reversed(s.runs), reversed(s.used)), start=2):
            st = r["analysis"]["stats"]
            cells = [
                summary.when(r["capture"].get("started")),
                f"{st['duration_s']:.0f} s",
                f"{st['avg_fps']:,.1f}",
                f"{st['p1_fps']:,.1f}",
                f"{st.get('spike_time_pct') or 0:.2f}%",
            ]
            widgets: list[tk.Widget] = []
            for c, text in enumerate(cells):
                w = label(grid, t, text, font="mono_sm", fg="text1" if ok else "text3",
                          bg="surface1")  # fmt: skip
                w.grid(row=i, column=c, sticky="w" if c == 0 else "e", pady=sp("xs"),
                       padx=(0, sp("lg") if c == 4 else 0))  # fmt: skip
                widgets.append(w)
            status = frame(grid, t, "surface1")
            status.grid(row=i, column=5, sticky="w")
            lamp = Lamp(status, t, "ok" if ok else "warn")
            lamp.pack(side="left", padx=(0, sp("sm")))
            word = silk(status, t, "Counts" if ok else "Left out", bg="surface1",
                        fg="text3" if ok else "text2")  # fmt: skip
            word.pack(side="left")
            widgets += [status, lamp, word]
            for w in widgets:
                w.bind("<Button-3>", lambda e, f=folder: self._run_menu(e, s, f))
                w.bind("<Double-1>", lambda _e, f=folder: _open(f))

        def warning(text: str) -> None:
            # a warning lamp and a text1 sentence: status colours never colour text (S1-04)
            r = frame(p, t, "surface1")
            r.pack(fill="x", padx=sp("md"), pady=(0, sp("sm_plus")))
            Lamp(r, t, "warn").pack(side="left", anchor="n", pady=(mid(t, "body_sm", px(8)), 0),
                                    padx=(0, sp("sm")))  # fmt: skip
            RichText(r, t, text, fg="text1", bg="surface1").pack(side="left", fill="x",
                                                                 expand=True)  # fmt: skip

        if s.spread:
            warning(
                "These runs disagree beyond run-to-run noise and none stands out. Run the scene"
                " once more, or take a run out if something changed between them."
            )
        if s.mixed:
            what = ", ".join(f"{k} {a} → {b}" for k, a, b in s.mixed[:3])
            more = f" and {len(s.mixed) - 3} more" if len(s.mixed) > 3 else ""
            warning(
                f"Not the same in every run: {what}{more}. A bundle's numbers mean most when its"
                " runs are repeats of one setup."
            )
        p.pack(fill="x", pady=(0, sp("md")), before=self.scope_panel)

    def _run_menu(self, event, s: feed.Setup, folder: Path) -> None:
        m = self._menu()
        m.add_command(label="Open folder", command=lambda: _open(folder))
        m.add_command(
            label="Copy this run's report", command=lambda: self._copy_report_of(folder, True)
        )
        m.add_separator()
        m.add_command(
            label="Take out of the bundle",
            command=lambda: self._save_user([folder], bundle=None),
        )
        m.add_command(label="Delete this run…", command=lambda: self.ask_delete([folder]))
        try:
            m.tk_popup(event.x_root, event.y_root)
        finally:
            m.grab_release()

    # --- data ---------------------------------------------------------------------------------

    def result_for(self, folder: Path) -> dict:
        return next(r for f, r in self.captures if f == folder)

    @property
    def on_page(self) -> bool:
        """A page fills the main column (a profile, a baseline, System tweaks): no row is
        shown, so none is drawn as selected."""
        return bool(self.profile_key or self.view_tweaks or self.view_market)

    def current_result(self) -> dict | None:
        if not self.selected or self.on_page:
            return None
        try:
            return self.view_for(self.selected[-1])
        except StopIteration:
            return None

    def trace_folder(self, folder: Path) -> Path:
        """The run whose trace stands for a row (the newest run that counts)."""
        s = self.setup_for(folder)
        return s.trace_folder if s else folder

    def refresh_history(self, select_first=False, select: Path | None = None) -> None:
        self.captures_sig = capture.captures_signature(self.captures_root)
        self.captures_checked = time.monotonic()
        self.captures = [
            (f, r)
            for f, r in capture.list_captures(self.captures_root)
            if isinstance(r, dict) and "analysis" in r
        ]
        known = {f for f, _ in self.captures}
        self.selected = [f for f in self.selected if f in known]
        if select and select in known:
            self.selected = [select]
            self.profile_key = None
        elif (select_first or not self.selected) and self.captures:
            self.selected = [self.captures[0][0]]
        self.render_rail()
        self.render_main()

    def select(self, folder: Path, add: bool) -> None:
        if self.on_page:  # leaving a page: a plain click shows the row
            self.profile_key = None
            self.view_tweaks = False
            self.view_market = False
            if not add:
                self.selected = []
        if add and self.selected and folder not in self.selected:
            self.selected = [*self.selected, folder]  # Ctrl+click adds; two rows compare
        elif add and folder in self.selected and len(self.selected) > 1:
            self.selected.remove(folder)  # Ctrl+click on a selected row takes it out
        elif not add and self.selected == [folder]:
            return
        else:
            self.selected = [folder]
        self.render_rail()
        self.render_main()
        if len(self.selected) == 2:
            self.tabs.select("Compare")

    def load_trace(self) -> None:
        folder = self.trace_folder(self.selected[-1]) if self.selected else None
        if folder is None:
            return
        if folder in self.traces:
            self._show_trace(self.traces[folder])
            return
        self.scope.show(None, "READING FRAMES")
        self._set_scale("")
        self._request_trace(folder)

    def _show_trace(self, tr: tracemod.Trace | None) -> None:
        self.scope.show(tr, "" if tr else "NO TRACE FOR THIS CAPTURE")
        self._set_scale(self.scope.scale_text())
        self._paint_channels()

    def _request_trace(self, folder: Path) -> None:
        if folder in self.loading:
            return
        self.loading.add(folder)
        result = self.result_for(folder)

        def work() -> None:
            try:
                tr = tracemod.get(folder, result)
            except Exception:  # a broken CSV must not break the window  # noqa: BLE001
                tr = None
            self.events.put(("trace", {"folder": folder, "trace": tr}))

        threading.Thread(target=work, daemon=True).start()

    # --- sharing with the dataset -------------------------------------------------------------

    def sharing(self) -> bool:
        """On, and agreed to for what this version shares."""
        return (
            self.sharer.available
            and self.settings.get("share") is True
            and int(self.settings.get("share_version") or 0) >= share.CONSENT_VERSION
        )

    def _share_status(self, outcome: share.Outcome | None = None) -> tuple[str, str, str]:
        if not self.sharing():
            return ("idle", "Sharing", "off")
        if outcome and outcome.error:
            return ("warn", "Sharing", "retries later")
        if self.share_busy:
            return ("info", "Sharing", "sending")
        total = outcome.total if outcome else self.sharer.total
        return ("ok", "Sharing", f"{total} shared")

    def consent_issue(self) -> tuple[str, str, list] | None:
        """Asked once (again when CONSENT_VERSION rises): share with the Frametrace dataset?"""
        if not self.sharer.available or self.sharing() or self.settings.get("share") is False:
            return None
        return (
            "info",
            (
                "Help build Frametrace's game skills and tweak presets: share your captures,"
                " comparisons and system tests, saved ones included, with the open Frametrace"
                " dataset? Sent: frame times and test results, the game and its settings, your"
                " hardware and Windows settings."
                " Never sent: names, account IDs, file paths or the other apps you had open."
                " Turn it off or delete what you shared at any time."
            ),
            [("Share", self.consent_yes), ("Don't share", self.consent_no),
             ("What's sent", self.open_privacy)],
        )  # fmt: skip

    def consent_yes(self) -> None:
        self.share_var.set(True)
        self.apply_share()
        self.show_note("Sharing is on. Thank you!", "")

    def consent_no(self) -> None:
        self.share_var.set(False)
        self.apply_share()

    def open_privacy(self) -> None:
        import webbrowser

        webbrowser.open(share.PRIVACY_URL)

    def apply_share(self) -> None:
        self.settings["share"] = bool(self.share_var.get())
        if self.settings["share"]:
            self.settings["share_version"] = share.CONSENT_VERSION
        save_settings(self.settings)
        self.share_status = self._share_status()
        self.render_setup()
        self._render_foot()
        self.kick_share()

    def kick_share(self) -> None:
        """Send whatever changed since the last sync, on a worker thread."""
        if not self.sharing():
            return
        if self.share_busy:
            self.share_again = True
            return
        self.share_busy, self.share_again = True, False
        captures = list(self.captures)
        tests_dir = self.systests_dir()

        def work() -> None:
            outcome = self.sharer.sync(captures, share.load_systests(tests_dir))
            self.events.put(("shared", {"outcome": outcome}))

        threading.Thread(target=work, daemon=True).start()

    def note_comparison(self, fa: Path, fb: Path, copied: bool = False) -> None:
        """Note the pair for sharing as the Compare view shows it: a bundle is its runs combined."""
        if not self.sharing():
            return
        runs: list[tuple[list[Path] | None, str | None]] = [(None, None), (None, None)]
        keys = self.compare_keys()
        if len(keys) == 2:
            sides = []
            for key in keys:  # in compare_pair()'s order
                s = self.setup_for(key)
                bundle = s is not None and s.parent is None and s.is_bundle
                sides.append(
                    (
                        self.view_for(key)["capture"].get("started", ""),
                        self.trace_folder(key),
                        ([f for f, _ in s.used_runs], s.bundle) if bundle else (None, None),
                    )
                )
            if not self.against_baseline():  # the baseline is A whatever the times
                sides.sort(key=lambda x: x[0])
            if [x[1] for x in sides] == [fa, fb]:
                runs = [x[2] for x in sides]
        (a_runs, a_bundle), (b_runs, b_bundle) = runs
        self.sharer.note_pair(
            fa, fb, self.goal_key(), self.target_fps(), copied=copied,
            a_runs=a_runs, b_runs=b_runs, a_bundle=a_bundle, b_bundle=b_bundle,
        )  # fmt: skip
        self.kick_share()

    def ask_forget(self) -> None:
        self.confirm = (
            (
                "Delete everything you've shared and turn sharing off? It's removed from the"
                " inbox now and from the public dataset at its next daily export. Copies other"
                " people already downloaded can't be recalled, but they can't be linked to you."
            ),
            [("Delete", self.do_forget), ("Cancel", self.cancel_confirm)],
        )
        self.render_setup()

    def do_forget(self) -> None:
        self.confirm = None
        self.render_setup()
        old_id = self.sharer.contributor  # named in the note: its page goes at the next export

        def work() -> None:
            try:
                n = self.sharer.forget()
                self.events.put(("forgot", {"deleted": n, "error": None, "id": old_id}))
            except Exception as e:  # a failed delete must be reported, never lost  # noqa: BLE001
                self.events.put(("forgot", {"deleted": 0, "error": str(e)}))

        threading.Thread(target=work, daemon=True).start()

    # --- setup checks ------------------------------------------------------------------------

    def check_setup(self) -> None:
        try:
            exe = presentmon.find_presentmon()
        except presentmon.PresentMonNotFound:
            self.pm_status = ("error", "PresentMon", "not downloaded")
            self.trace_status = ("idle", "Trace access", "unknown")
            self.setup_issue = (
                "warn",
                (
                    "PresentMon (Intel's free frame-capture tool) isn't downloaded yet. "
                    "Frametrace fetches it from GitHub and checks its SHA-256."
                ),
                [("Download PresentMon", self.download_presentmon)],
            )
            self.start_btn.set_enabled(False)
            self.render_setup()
            self._render_foot()
            self.set_status()
            return
        self.pm_status = ("ok", "PresentMon", presentmon.identify(exe))
        ok, _why = presentmon.can_trace()
        if not ok:
            self.trace_status = ("error", "Trace access", "needs admin")
            self.setup_issue = (
                "error",
                (
                    "Recording needs administrator rights, or your account in the Performance Log "
                    "Users group (one-time setup, then sign out and back in)."
                ),
                [
                    ("Restart as administrator", self.restart_as_admin),
                    ("One-time setup", self.add_to_perf_log_users),
                ],
            )
            self.start_btn.set_enabled(False)
        else:
            self.trace_status = ("ok", "Trace access", "granted")
            self.setup_issue = None
            self.start_btn.set_enabled(True)
        self.render_setup()
        self._render_foot()
        self.set_status()
        self.recorder = capture.Recorder(
            exe,
            lambda kind, payload: self.events.put((kind, payload)),
            root=self.captures_root,
            system_provider=self.system_for_capture,
        )
        self.apply_hotkey()

    def download_presentmon(self) -> None:
        self.setup_issue = ("info", "Downloading PresentMon 2.6.0 and checking its SHA-256...", [])
        self.render_setup()
        self.set_status()

        def work() -> None:
            lines: list[str] = []
            ok = download.ensure_presentmon(say=lines.append)
            self.events.put(("download", {"ok": ok, "log": "\n".join(lines)}))

        threading.Thread(target=work, daemon=True).start()

    def restart_as_admin(self) -> None:
        exe = Path(sys.executable)
        pyw = exe.with_name("pythonw.exe")
        cwd = str(Path(__file__).resolve().parent.parent)
        rc = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", str(pyw if pyw.exists() else exe), "-m frametrace", cwd, 1
        )
        if rc > 32:
            self.on_close()

    def add_to_perf_log_users(self) -> None:
        member = f"{os.environ.get('USERDOMAIN', '')}\\{os.environ.get('USERNAME', '')}".strip("\\")
        cmd = f"Add-LocalGroupMember -SID 'S-1-5-32-559' -Member '{member}'"
        rc = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", "powershell.exe", f'-NoProfile -Command "{cmd}"', None, 0
        )
        if rc > 32:
            self.setup_issue = (
                "info",
                (
                    "Added your account to Performance Log Users (if you approved the prompt). "
                    "Sign out of Windows and back in, then start Frametrace again."
                ),
                [],
            )
            self.render_setup()

    # --- system info -------------------------------------------------------------------------

    def _load_system(self) -> None:
        info = sysinfo.collect()
        self.events.put(("system", {"info": info}))

    def system_for_capture(self) -> sysinfo.SystemInfo:
        """Called on the analysis thread: hardware from startup, settings read fresh."""
        return sysinfo.refresh_settings(self.system) if self.system else sysinfo.collect()

    # --- hotkey and capture ------------------------------------------------------------------

    def apply_hotkey(self) -> None:
        key = self.hotkey_var.get().strip()
        if self.listener and self.listener.hotkey == key and self.listener.is_alive():
            self.set_hotkey_note("", "text3")
            return
        try:
            new = hotkey.HotkeyListener(key, lambda: self.events.put(("hotkey", {})))
        except ValueError as e:
            self.set_hotkey_note(str(e), "warning")
            return
        if self.listener:
            self.listener.stop()
        error = new.start_and_wait()
        if error:
            self.listener = None
            self.set_hotkey_note(error, "warning")
        else:
            self.listener = new
            self.set_hotkey_note("", "text3")
            self.save()
        if self.start_btn.key:
            self.start_btn.key.configure(text=key)
        self.set_status()

    def set_hotkey_note(self, text: str, color: str) -> None:
        self.hotkey_note = (text, color)
        self._show_hotkey_note()

    def _show_hotkey_note(self) -> None:
        text, _color = self.hotkey_note
        try:
            self.hotkey_label.set(text)
            if text:
                self.hotkey_note_box.grid()
            else:
                self.hotkey_note_box.grid_remove()
            # the field says it too: an error border while the key is refused
            self.hotkey_box.state(["invalid"] if text else ["!invalid"])
        except (tk.TclError, AttributeError):
            pass
        self._paint_capture_more()

    def current_settings(self) -> capture.CaptureSettings:
        length = None if self.manual_var.get() else self.length_seconds()
        return capture.CaptureSettings(
            length_s=length,
            process_name=self.process_var.get().strip() or None,
            goal=self.goal_key(),
            target_fps=self.target_fps(),
            benchmark=self.benchmark_var.get().strip() or None,
        )

    def length_seconds(self) -> int:
        try:
            return max(5, min(3600, int(float(self.length_var.get()))))
        except ValueError:
            return DEFAULTS["length_s"]

    def toggle_capture(self) -> None:
        if not self.recorder or not self.start_btn.enabled:
            return
        if self.ext_running() and self.recorder.state == "idle":
            self.show_note(
                "An auto benchmark is recording.", "Stop it on the game's page first.", "warn"
            )
            return
        self.recorder.toggle(self.current_settings())

    def set_status(self) -> None:
        t = self.t
        state = self.recorder.state if self.recorder else "idle"
        for child in self.status_hint.winfo_children():
            child.destroy()
        key = self.hotkey_var.get() or "the hotkey"
        hint = frame(self.status_hint, t)
        hint.pack(side="left")
        if self.setup_issue and self.setup_issue[0] in ("error", "warn", "info"):
            busy = self.setup_issue[0] == "info"
            self.status_lamp.set("info" if busy else "warn")
            set_silk(self.status_word, "Setup")
            text = self.setup_issue[1] if busy else "Finish the setup below to record."
            # numbers in Plex Mono, even in the hint ("Downloading PresentMon 2.6.0")
            self._rich(hint, text, "caption", "mono_xs", "text3", "text1").pack(side="left")
            self.start_btn.set_text("Start capture")
        elif state == "recording" and self.recorder:
            secs, length = self.recorder.elapsed(), self.recorder.length_s
            self.status_lamp.set("error")
            set_silk(self.status_word, "Rec")
            label(
                hint, t, _clock(secs) + (f" / {_clock(length)}" if length else ""), font="mono_sm"
            ).pack(side="left")
            label(hint, t, "   press ", font="caption", fg="text3").pack(side="left")
            KeyCap(hint, t, key).pack(side="left")
            label(hint, t, " to stop", font="caption", fg="text3").pack(side="left")
            self.start_btn.set_text("Stop capture")
            self.start_btn.set_enabled(True)
        elif state == "idle" and self.ext_running() and self.ext_run:
            run = self.ext_run
            self.status_lamp.set("warn" if run["state"] == "stopping" else "info")
            set_silk(self.status_word, "Auto")
            last = run["lines"][-1] if run["lines"] else "starting"
            self._rich(
                hint, f"{run['name']}: {self._fit(last, 'caption', px(420))}", "caption",
                "mono_xs", "text3", "text1",
            ).pack(side="left")  # fmt: skip
            self.start_btn.set_text("Start capture")
            self.start_btn.set_enabled(False)
        elif state in ("stopping", "analyzing"):
            self.status_lamp.set("info")
            set_silk(self.status_word, "Analyzing")
            label(
                hint, t, "Stopping PresentMon and reading the frames.", font="caption", fg="text3"
            ).pack(side="left")
            # a click would do nothing while the frames are read: the button keeps its label
            # and goes dim (it loses its yellow) until the capture is done (design audit S3-02)
            self.start_btn.set_text("Start capture")
            self.start_btn.set_enabled(False)
        else:
            self.status_lamp.set("ok")
            set_silk(self.status_word, "Ready")
            label(hint, t, "Press ", font="caption", fg="text3").pack(side="left")
            KeyCap(hint, t, key).pack(side="left")
            what = (
                "until you press it again"
                if self.manual_var.get()
                else f"a {self.length_seconds()} s capture"
            )
            tag = self.benchmark_var.get().strip()
            if tag:
                what += " of "
            self._rich(hint, f" in game to start {what}", "caption", "mono_xs", "text3",
                       "text1").pack(side="left")  # fmt: skip
            if tag:  # the tag the run will get, in the user's words
                label(hint, t, self._fit(tag, "caption", px(220)), font="caption",
                      fg="text1").pack(side="left")  # fmt: skip
            self.start_btn.set_text("Start capture")
            self.start_btn.set_enabled(self.setup_issue is None)
        self.draw_progress()

    def draw_progress(self) -> None:
        c = self.progress
        c.delete("all")
        if not (self.recorder and self.recorder.state == "recording"):
            return
        length, w = self.recorder.length_s, c.winfo_width()
        if not length:  # manual: no end to measure against, so no bar
            return
        frac = min(1.0, self.recorder.elapsed() / length)
        c.create_rectangle(0, 0, w * frac, px(2), fill=self.t.c["text1"], width=0)  # neutral

    def save(self) -> None:
        self.settings.update(
            hotkey=self.listener.hotkey if self.listener else self.settings["hotkey"],
            length_s=self.length_seconds(),
            manual=self.manual_var.get(),
            process_name=self.process_var.get().strip(),
            benchmark=" ".join(self.benchmark_var.get().split())[:80],
            sound=self.sound_var.get(),
            goal=self.goal_key(),
            target_fps=self.target_fps() or "",
        )
        save_settings(self.settings)
        self._paint_capture_more()
        if self.recorder is None or self.recorder.state == "idle":
            self.set_status()
            if not self.current_result():
                self.fill_summary(None, None)

    def toggle_theme(self) -> None:
        name = self.theme_var.get()
        if name == self.t.name:  # called directly, not from the switch: flip
            name = "light" if self.t.dark else "dark"
            self.theme_var.set(name)
        self.settings["theme"] = name
        save_settings(self.settings)
        tab = self.tabs.current
        self.build()
        if tab != "Summary":
            self.tabs.select(tab)

    # --- events ------------------------------------------------------------------------------

    def poll(self) -> None:
        if self.closed:
            return
        try:
            while True:
                kind, payload = self.events.get_nowait()
                self.handle(kind, payload)
        except queue.Empty:
            pass
        if self.recorder and self.recorder.state == "recording":
            self.set_status()
            self.update_recording()
        self.watch_captures()
        self.poll_job = self.root.after(100, self.poll)

    CAPTURES_CHECK_S = 2.0  # how often the captures folder is looked at

    def watch_captures(self) -> None:
        """Show runs saved outside this window (an extension's, from the command line) and
        changes to saved ones, within a couple of seconds and without moving the selection."""
        now = time.monotonic()
        if now - self.captures_checked < self.CAPTURES_CHECK_S:
            return
        self.captures_checked = now
        if self.recorder and self.recorder.state != "idle":
            return  # this window's own capture refreshes the list when it's saved
        if capture.captures_signature(self.captures_root) != self.captures_sig:
            self.refresh_history()

    def handle(self, kind: str, p: dict) -> None:
        if kind == "hotkey":
            self.toggle_capture()
        elif kind == "started":
            self.profile_key = None
            self.view_tweaks = False
            self.view_market = False
            if self.sound_var.get():
                capture.beep("start")
            self.capture_error = None
            self.render_setup()
            who = p.get("foreground") or "?"
            self.record_info = {"sub": f"window in front: {who}"}
            self.tabs.select("Summary", notify=False)
            self.render_main()
            self.set_status()
        elif kind == "stopping":
            if self.sound_var.get():
                capture.beep("stop")
            self.render_main()
            self.set_status()
        elif kind == "done":
            self.record_info = {}
            folder = p.get("folder")
            self.traces.pop(folder, None)
            self.refresh_history(select=folder)
            self.set_status()
            self.shown_text = p["report"]
            self.copy_shown(note="Report copied to the clipboard.")
            self.kick_share()
            if self.tweak_queue is not None and folder:
                self.queue_capture(Path(folder))
        elif kind == "error":
            if self.sound_var.get():
                capture.beep("error")
            self.record_info = {}
            self.capture_error = "Capture failed. " + p["message"]
            self.render_setup()
            self.render_main()
            self.set_status()
        elif kind == "ext_line":
            run = self.ext_run
            if run is not None:
                run["lines"] = [*run["lines"], p["text"]][-EXT_LINES:]
                self._repaint_ext()
                self.set_status()
        elif kind in ("market_index", "market_installed", "market_custom", "market_error"):
            self.market_event(kind, p)
        elif kind == "ext_done":
            self.ext_finished(p.get("code", 1), p.get("error"))
        elif kind == "system":
            self.system = p["info"]
            self._render_foot()
        elif kind == "shared":
            self.share_busy = False
            self.share_status = self._share_status(p["outcome"])
            self._render_foot()
            if self.share_again:
                self.kick_share()
        elif kind == "forgot":
            if p["error"]:
                self.capture_error = "Couldn't delete your shared data: " + p["error"]
                self.render_setup()
            else:
                n = p["deleted"]
                self.share_var.set(False)  # turning it on again starts over with a new ID
                self.settings["share"] = False
                save_settings(self.settings)
                self.show_note(
                    f"Deleted {n} shared item{'s' if n != 1 else ''}. Sharing is off.",
                    p.get("id", ""),
                )
            self.share_status = self._share_status()
            self._render_foot()
        elif kind == "tweak_states":
            self.tweak_reading = False
            self.tweak_machine = p.get("machine") or self.tweak_machine
            self.x3d_status = p.get("x3d") or self.x3d_status
            if p["states"] is not None:
                self.tweak_states = p["states"]
            self.queue_next()
            self._refresh_tweaks()
        elif kind == "tweaked":
            self.tweaked(p)
        elif kind == "systest":
            self.quick_tested(p)
        elif kind == "trace":
            self.traces[p["folder"]] = p["trace"]
            self.loading.discard(p["folder"])
            if (
                self.selected
                and self.trace_folder(self.selected[-1]) == p["folder"]
                and not self.on_page
                and not (
                    self.recorder and self.recorder.state in ("recording", "stopping", "analyzing")
                )
            ):
                self._show_trace(p["trace"])
            if self.shown == "Compare" and p["folder"] in getattr(self, "compare_folders", ()):
                self.draw_compare_scope()
        elif kind == "download":
            if p["ok"]:
                self.check_setup()
            else:
                self.setup_issue = (
                    "error",
                    "Download failed: " + p["log"][-400:],
                    [("Retry", self.download_presentmon)],
                )
                self.render_setup()
            self.set_status()

    # --- actions ------------------------------------------------------------------------------

    def _to_clipboard(self, text: str) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()

    def copy_shown(self, note: str = "") -> None:
        if not self.shown_text:
            return
        self._to_clipboard(self.shown_text)
        what = {
            "Compare": "Comparison", "Profile": "Profile", "Baseline": "Baseline",
            "Tweaks": "Tweak list", "Market": "Market list",
        }.get(self.shown, "Report")  # fmt: skip
        if self.shown == "Compare" and len(getattr(self, "compare_folders", ())) == 2:
            self.note_comparison(*self.compare_folders, copied=True)
        self.show_note(
            note or f"{what} copied to the clipboard.", f"{len(self.shown_text):,} chars"
        )

    def show_note(self, text: str, detail: str = "", level: str = "ok") -> None:
        """A short confirmation in the action row; its lamp says how it went (a failure is
        never a green lamp: design audit S3-01)."""
        t = self.t
        for child in self.note.winfo_children():
            child.destroy()
        box = tk.Frame(
            self.note,
            bg=t.c["surface1"],
            highlightthickness=1,
            highlightbackground=t.c["border_visible"],
            padx=sp("sm_plus"),
            pady=sp("sm"),
        )
        box.pack()
        Lamp(box, t, level).pack(side="left", padx=(0, sp("sm")))
        self._rich(box, text, "body_sm", "mono_sm", "text1", "text1").pack(side="left")
        if detail:
            label(box, t, detail, font="mono_xs", fg="text3", bg="surface1").pack(
                side="left", padx=(sp("sm"), 0)
            )
        if self.note_job:
            self.root.after_cancel(self.note_job)
        self.note_job = self.root.after(NOTE_MS, self._clear_note)

    def _clear_note(self) -> None:
        self.note_job = None
        try:
            for child in self.note.winfo_children():
                child.destroy()
        except tk.TclError:
            pass

    def open_selected(self) -> None:
        if self.view_market:  # where extensions are installed
            root = self.extensions_root or extension.ROOT
            root.mkdir(parents=True, exist_ok=True)
            _open(root)
            return
        if self.view_tweaks:  # tweaks.json and restore-tweaks.cmd
            tweaks.STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
            _open(tweaks.STORE_PATH.parent)
            return
        if self.selected:
            _open(self.folder_of(self.selected[-1]))
        else:
            root = self.captures_root or capture.DEFAULT_ROOT
            root.mkdir(parents=True, exist_ok=True)
            _open(root)

    # --- shutdown ----------------------------------------------------------------------------

    def on_close(self) -> None:
        if self.ext_running() and not self.close_after_ext:
            text = (
                "An auto benchmark is running. Stop it and close Frametrace? The game closes "
                "and any file the extension changed is put back first."
            )
            self.confirm = (
                text,
                [("Stop and close", self._stop_then_close), ("Keep running", self.cancel_confirm)],
            )
            self.render_setup()
            return
        if self.ext_running():
            return  # stopping: ext_finished closes the window
        self.closed = True
        for job in (self.poll_job, self.note_job):
            if job:
                try:
                    self.root.after_cancel(job)
                except tk.TclError:
                    pass
        if self.listener:
            self.listener.stop()
        if self.recorder and self.recorder.state == "recording":
            try:  # don't leave an ETW session running
                subprocess.run(
                    presentmon.terminate_command(self.recorder.exe),
                    timeout=10,
                    capture_output=True,
                    check=False,
                    creationflags=capture.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
            except (OSError, subprocess.SubprocessError):
                pass
        self.root.destroy()


class TextDialog:
    """A small modal question with one text field, in the window's theme."""

    @staticmethod
    def ask(
        app: App,
        title: str,
        prompt: str,
        initial: str = "",
        choices: list[str] | None = None,
        action: str = "Save",
    ) -> str | None:
        """The text entered (may be empty), or None when cancelled. action: the primary
        button's word."""
        t, root = app.t, app.root
        win = tk.Toplevel(root, bg=t.c["background"])
        win.withdraw()  # placed over the window first, then shown (it flashed at 0, 0)
        win.title(title)
        win.transient(root)
        win.resizable(False, False)
        win.bind("<Map>", lambda e: e.widget is win and theme.set_title_bar(win, t.dark, t.c))
        body = frame(win, t)
        body.pack(fill="both", padx=sp("lg"), pady=(sp("md"), sp("md")))
        # the prompt's measure: 392 px between 24 px sides is the modal's 440 px
        tk.Frame(body, width=px(392), height=0, bg=t.c["background"]).pack(anchor="w")
        app._rich(body, title, "subheading", "mono", "text1", "text1").pack(anchor="w")
        RichText(body, t, prompt, fg="text2", bg="background").pack(
            fill="x", pady=(sp("sm"), sp("md"))
        )
        var = tk.StringVar(value=initial)
        if choices:
            field = ttk.Combobox(body, textvariable=var, values=choices, font=t.fonts["body_sm"])
        else:
            field = ttk.Entry(body, textvariable=var, font=t.fonts["body_sm"])
        field.pack(fill="x")
        out: dict[str, str | None] = {"value": None}

        def done(value: str | None) -> None:
            out["value"] = value
            win.grab_release()
            win.destroy()

        row = frame(body, t)
        row.pack(fill="x", pady=(sp("md"), 0))
        FlatButton(row, t, action, lambda: done(var.get().strip()), "primary", small=True).pack(
            side="right"
        )
        FlatButton(row, t, "Cancel", lambda: done(None), "ghost", small=True).pack(
            side="right", padx=(0, sp("sm"))
        )
        win.bind("<Return>", lambda _e: done(var.get().strip()))
        win.bind("<Escape>", lambda _e: done(None))
        win.protocol("WM_DELETE_WINDOW", lambda: done(None))

        def place() -> None:
            # centred over the window a third of the way down: read both after layout, or the
            # dialog lands at the screen's corner (design audit S4-08)
            root.update_idletasks()
            win.update_idletasks()
            w = win.winfo_width() if win.winfo_ismapped() else win.winfo_reqwidth()
            h = win.winfo_height() if win.winfo_ismapped() else win.winfo_reqheight()
            x = root.winfo_rootx() + (root.winfo_width() - w) // 2
            y = root.winfo_rooty() + (root.winfo_height() - h) // 3
            win.geometry(f"+{max(0, x)}+{max(0, y)}")

        place()
        win.deiconify()
        win.after_idle(place)
        field.focus_set()
        field.select_range(0, "end")
        field.icursor("end")
        try:
            win.grab_set()
        except tk.TclError:  # another grab (a menu) is still active
            pass
        root.wait_window(win)
        return out["value"]


def _open(path: Path) -> None:
    if os.name == "nt":
        os.startfile(path)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


def main() -> int:
    if sys.platform == "win32":
        try:  # crisp text on high-DPI screens
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
        try:  # group the window under Frametrace's own icon in the taskbar, not Python's
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except (AttributeError, OSError):
            pass
    theme.load_fonts()  # before Tk enumerates fonts
    root = tk.Tk()
    App(root)
    root.mainloop()
    return 0
