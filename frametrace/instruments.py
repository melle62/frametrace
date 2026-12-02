"""Instrument widgets for the Frametrace window: buttons, lamps, readouts, the scope.

Plain tk widgets with explicit colors from frametrace.theme, so the window looks the
same on every Windows version. Every widget takes the Theme it draws with; switching
between dark and light rebuilds the window. Pixel sizes go through theme.px() so the
layout keeps its proportions on 125% and 150% displays.
"""

from __future__ import annotations

import math
import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable

from frametrace.summary import number_runs
from frametrace.theme import CONTROL, Theme, mix, px, sp, track
from frametrace.trace import Trace

NBSP = "\u00a0"
LAMP = {"ok": "success", "warn": "warning", "error": "error", "info": "text3", "idle": "text4"}
HITCH_TICKS = 20  # the scope ticks the worst hitches only: a hitchy run stays readable


def mid(t: Theme, font: str, height: int) -> int:
    """Top padding that centres something `height` px tall on the first line of `font`."""
    return max(0, (t.fonts[font].metrics("linespace") - height) // 2)


def baseline_gap(t: Theme, big: str, small: str) -> int:
    """Bottom padding that sets `small` text on the baseline of `big` text beside it."""
    return max(0, t.fonts[big].metrics("descent") - t.fonts[small].metrics("descent"))


def label(parent, t: Theme, text="", font="body_sm", fg="text1", bg="background", **kw) -> tk.Label:
    opts = {"bd": 0, "padx": 0, "pady": 0, **kw}
    return tk.Label(parent, text=text, font=t.fonts[font], fg=t.c[fg], bg=t.c[bg], **opts)


def silk(parent, t: Theme, text: str, bg="background", fg="text3", **kw) -> tk.Label:
    """A silk-screen label: small, uppercase, tracked, quiet."""
    return label(parent, t, track(text.upper()), font="label", fg=fg, bg=bg, **kw)


def set_silk(widget: tk.Label, text: str) -> None:
    widget.configure(text=track(text.upper()))


def frame(parent, t: Theme, bg="background", border: str | None = None, **kw) -> tk.Frame:
    extra = (
        {"highlightthickness": 1, "highlightbackground": t.c[border], "highlightcolor": t.c[border]}
        if border
        else {"highlightthickness": 0}
    )
    return tk.Frame(parent, bg=t.c[bg], bd=0, **extra, **kw)


def rule(parent, t: Theme, color="border", vertical=False) -> tk.Frame:
    f = tk.Frame(parent, bg=t.c[color], bd=0, highlightthickness=0)
    f.configure(width=1) if vertical else f.configure(height=1)
    return f


def swatch(parent, t: Theme, key: str) -> tk.Frame:
    """An 8 px channel swatch (legend chip). Square like a lamp, but it names a signal."""
    return tk.Frame(parent, width=px(8), height=px(8), bg=t.c[key], bd=0, highlightthickness=0)


class SilkHint(tk.Frame):
    """A silk-screen hint whose counts and keys are Plex Mono: 3 SELECTED · CTRL+G GROUP.
    Mark keys the number finder doesn't know with ticks: "`Del` · `Esc`"."""

    def __init__(self, parent, t: Theme, bg="background", fg="text3"):
        super().__init__(parent, bg=t.c[bg])
        self.t, self.bgkey, self.fgkey, self.text = t, bg, fg, ""

    def set(self, text: str) -> None:
        self.text = text
        for w in self.winfo_children():
            w.destroy()
        for part, is_num in number_runs(text):
            if is_num:
                label(self, self.t, part.upper(), font="mono_xs", fg=self.fgkey, bg=self.bgkey)
            else:
                silk(self, self.t, part, bg=self.bgkey, fg=self.fgkey)
        for w in self.winfo_children():
            w.pack(side="left")


class PanelHead(tk.Frame):
    """A panel's head: silk title, a mono scale and chips on the right.

    When it's narrow the scale steps aside first (a clipped scale reads wrong), then the title
    drops its suffix, then the chips take a line of their own under the title: a chip or a
    word is never cut (design audit S4-05, S4-06). Put the chips in .chips.
    """

    def __init__(self, parent, t: Theme, bg="surface1"):
        super().__init__(parent, bg=t.c[bg])
        self.t = t
        self.line = frame(self, t, bg)
        self.line.pack(fill="x")
        self.title = silk(self.line, t, "", bg=bg)
        self.title.pack(side="left")
        self.scale = label(self.line, t, "", font="mono_xs", fg="text3", bg=bg)
        self.chips = frame(self, t, bg)
        self.chips.pack(in_=self.line, side="right")
        self.names = ("", "")
        self.state: tuple | None = None
        self.bind("<Configure>", lambda _e: self.fit(), add="+")

    def set_title(self, full: str, short: str | None = None) -> None:
        self.names = (full, short or full)
        self.state = None
        self.fit()

    def set_scale(self, text: str) -> None:
        self.scale.configure(text=text)
        self.state = None
        self.fit()

    def fit(self) -> None:
        full, short = self.names
        width = self.winfo_width()
        f, gap = self.t.fonts["label"], sp("sm_plus")

        def tw(s: str) -> int:
            return f.measure(track(s.upper()))

        chips = self.chips.winfo_reqwidth()
        scale = self.scale.winfo_reqwidth() + gap if self.scale.cget("text") else None
        if width <= 1 or (scale is not None and tw(full) + scale + gap + chips <= width):
            state = (full, scale is not None, False)
        elif tw(full) + gap + chips <= width:
            state = (full, False, False)
        elif tw(short) + gap + chips <= width:
            state = (short, False, False)
        else:
            state = (full if tw(full) <= width else short, False, True)
        if state == self.state:
            return
        self.state = state
        name, show_scale, own_line = state
        set_silk(self.title, name)
        if show_scale:
            self.scale.pack(in_=self.line, side="left", padx=(gap, 0), after=self.title)
        else:
            self.scale.pack_forget()
        self.chips.pack_forget()
        if own_line:
            self.chips.pack(in_=self, side="top", anchor="w", pady=(sp("xs"), 0))
        else:
            self.chips.pack(in_=self.line, side="right")


class Lamp(tk.Frame):
    """An 8 px square indicator. Always paired with a word."""

    def __init__(self, parent, t: Theme, level="idle", bg="background"):
        size = px(8)
        super().__init__(
            parent, width=size, height=size, bg=t.c[LAMP[level]], bd=0, highlightthickness=0
        )
        self.t = t
        self.pack_propagate(False)

    def set(self, level: str) -> None:
        self.configure(bg=self.t.c[LAMP[level]])


class KeyCap(tk.Label):
    """A keyboard key, e.g. F10."""

    def __init__(self, parent, t: Theme, text: str, on_accent=False):
        if on_accent:
            fg, bg, edge = t.c["on_accent"], t.c["trace"], mix(t.c["on_accent"], t.c["trace"], 0.35)
        else:
            fg, bg, edge = t.c["text1"], t.c["surface2"], t.c["border_visible"]
        super().__init__(
            parent, text=text, font=t.fonts["mono_xs"], fg=fg, bg=bg, padx=sp("xs"),
            pady=(px(20) - 2 - t.fonts["mono_xs"].metrics("linespace")) // 2,
            bd=0, highlightthickness=1, highlightbackground=edge, highlightcolor=edge,
        )  # fmt: skip


class FlatButton(tk.Frame):
    """Flat button. variant: primary (one per screen), secondary, ghost."""

    def __init__(
        self,
        parent,
        t: Theme,
        text: str,
        command: Callable[[], None] | None = None,
        variant="secondary",
        key: str | None = None,
        small=False,
    ):
        self.t, self.variant, self.command = t, variant, command
        self.enabled, self.hover, self.pressed = True, False, False
        self.parent_bg = parent.cget("bg")
        c = t.c
        # focus: Tk's ring in place of the edge. On the primary it is text1: accent is the
        # button's own fill in dark mode, so an accent ring wouldn't show (seen on Windows)
        ring = c["text1"] if variant == "primary" else c["accent"]
        super().__init__(
            parent, bg=self._bg(), bd=0, highlightthickness=1, highlightbackground=self._edge(),
            highlightcolor=ring, takefocus=1, cursor="hand2",
        )  # fmt: skip
        side, top = CONTROL["button_small" if small else "button"]
        pad = (px(side), px(top))
        self.text = tk.Label(
            self, text=text, font=t.fonts["button"], bg=self._bg(), fg=self._fg(), bd=0,
            padx=pad[0], pady=pad[1],
        )  # fmt: skip
        self.text.pack(side="left")
        self.key = None
        if key:
            self.key = KeyCap(self, t, key, on_accent=variant == "primary")
            self.key.pack(side="left", padx=(0, sp("sm")))
        for w in (self, self.text, *([self.key] if self.key else [])):
            w.bind("<Enter>", lambda _e: self._hover(True))
            w.bind("<Leave>", lambda _e: self._hover(False))
            w.bind("<ButtonPress-1>", lambda _e: self._press(True))
            w.bind("<ButtonRelease-1>", self._release)
        self.bind("<space>", lambda _e: self.invoke())
        self.bind("<Return>", lambda _e: self.invoke())

    def _bg(self) -> str:
        c, v = self.t.c, self.variant
        if not self.enabled:
            return c["surface1"] if v != "ghost" else self.parent_bg
        if v == "primary":
            return (
                c["trace_pressed"]
                if self.pressed
                else c["trace_hover"]
                if self.hover
                else c["trace"]
            )
        if v == "secondary":
            return c["surface1"] if self.pressed else c["surface3"] if self.hover else c["surface2"]
        return c["surface2"] if self.hover else self.parent_bg

    def _edge(self) -> str:
        c = self.t.c
        if self.variant == "ghost":
            return self._bg()
        if not self.enabled:
            return c["border"]
        return c["border_visible"] if self.variant == "secondary" else self._bg()

    def _fg(self) -> str:
        c = self.t.c
        if not self.enabled:
            return c["text4"]
        if self.variant == "primary":
            return c["on_accent"]
        if self.variant == "ghost" and not self.hover:
            return c["text2"]
        return c["text1"]

    def _paint(self) -> None:
        bg, fg = self._bg(), self._fg()
        self.configure(bg=bg, highlightbackground=self._edge())
        self.text.configure(bg=bg, fg=fg)
        if self.key is not None and self.variant == "primary":
            c = self.t.c
            if self.enabled:
                edge = mix(c["on_accent"], bg, 0.35)
                self.key.configure(bg=bg, fg=c["on_accent"], highlightbackground=edge)
            else:
                self.key.configure(bg=bg, fg=c["text4"], highlightbackground=c["border_visible"])

    def _hover(self, on: bool) -> None:
        self.hover = on and self.enabled
        if not on:
            self.pressed = False
        self._paint()

    def _press(self, on: bool) -> None:
        self.pressed = on and self.enabled
        self._paint()

    def _release(self, event) -> None:
        inside = self.winfo_containing(event.x_root, event.y_root) in (self, self.text, self.key)
        self._press(False)
        if inside:
            self.invoke()

    def invoke(self) -> None:
        if self.enabled and self.command:
            self.command()

    def set_enabled(self, enabled: bool) -> None:
        if enabled == self.enabled:
            return
        self.enabled = enabled
        if not enabled:
            self.hover = self.pressed = False
        self.configure(cursor="hand2" if enabled else "arrow", takefocus=1 if enabled else 0)
        self._paint()

    def set_text(self, text: str) -> None:
        self.text.configure(text=text)


class Segmented(tk.Frame):
    """Two or three mutually exclusive options in a well."""

    def __init__(
        self,
        parent,
        t: Theme,
        options: list[tuple[str, object]],
        variable: tk.Variable,
        command=None,
        font="caption",
    ):
        super().__init__(
            parent,
            bg=t.c["background"],
            highlightthickness=1,
            highlightbackground=t.c["border_visible"],
            highlightcolor=t.c["accent"],  # focus: the well's edge turns accent
            takefocus=1,
            padx=sp("2xs"),
            pady=sp("2xs"),
        )
        self.t, self.var, self.command, self.items = t, variable, command, []
        self.hover = None
        self.bind("<Left>", lambda _e: self._step(-1))
        self.bind("<Right>", lambda _e: self._step(1))
        self.bind("<space>", lambda _e: self._step(1))
        for text, value in options:
            item = tk.Label(
                self,
                text=text,
                font=t.fonts[font],
                bd=0,
                padx=sp("sm_plus"),
                pady=sp("xs"),
                cursor="hand2",
            )
            item.pack(side="left", padx=(0, sp("2xs")) if len(self.items) < len(options) - 1 else 0)
            item.bind("<Button-1>", lambda _e, v=value: self._pick(v))
            item.bind("<Enter>", lambda _e, v=value: self._hover(v))
            item.bind("<Leave>", lambda _e: self._hover(None))
            self.items.append((item, value))
        self._trace = variable.trace_add("write", lambda *_: self._paint())
        self.bind("<Destroy>", self._untrace, add="+")
        self._paint()

    def _untrace(self, event) -> None:
        if event.widget is self:
            try:
                self.var.trace_remove("write", self._trace)
            except tk.TclError:
                pass

    def _step(self, step: int) -> str:
        values = [v for _item, v in self.items]
        now = values.index(self.var.get()) if self.var.get() in values else 0
        self._pick(values[(now + step) % len(values)])
        return "break"

    def _pick(self, value) -> None:
        if self.var.get() == value:
            return
        self.var.set(value)
        if self.command:
            self.command()

    def _hover(self, value) -> None:
        self.hover = value
        self._paint()

    def _paint(self) -> None:
        c = self.t.c
        for item, value in self.items:
            on = self.var.get() == value
            item.configure(
                bg=c["surface3" if on else "surface2" if value == self.hover else "background"],
                fg=c["text1" if on or value == self.hover else "text3"],
            )


class Check(tk.Frame):
    """Square checkbox drawn on a canvas, with a label."""

    def __init__(
        self, parent, t: Theme, text: str, variable: tk.BooleanVar, command=None, bg="background"
    ):
        super().__init__(parent, bg=t.c[bg], cursor="hand2", takefocus=1, highlightthickness=1)
        self.configure(highlightbackground=t.c[bg], highlightcolor=t.c["accent"])
        self.t, self.var, self.command, self.bgkey, self.hover = t, variable, command, bg, False
        self.size = px(16)
        self.box = tk.Canvas(
            self, width=self.size, height=self.size, bg=t.c[bg], highlightthickness=0, bd=0
        )
        self.box.pack(side="left")
        lab = label(self, t, text, bg=bg)
        lab.pack(side="left", padx=(sp("sm"), 0))
        for w in (self, self.box, lab):
            w.bind("<Button-1>", lambda _e: self.toggle())
            w.bind("<Enter>", lambda _e: self._set_hover(True))
            w.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<space>", lambda _e: self.toggle())
        self._trace = variable.trace_add("write", lambda *_: self._paint())
        self.bind("<Destroy>", self._untrace, add="+")
        self._paint()

    def _untrace(self, event) -> None:
        if event.widget is self:
            try:
                self.var.trace_remove("write", self._trace)
            except tk.TclError:
                pass

    def toggle(self) -> None:
        self.var.set(not self.var.get())
        if self.command:
            self.command()

    def _set_hover(self, on: bool) -> None:
        self.hover = on
        self._paint()

    def _paint(self) -> None:
        c, b, s = self.t.c, self.box, self.size - 1
        b.delete("all")
        if self.var.get():
            # neutral, not yellow: yellow is the trace, the primary button, focus and the
            # selected row's edge only
            b.create_rectangle(0, 0, s, s, fill=c["text1"], outline=c["text1"])
            k = self.size / 16
            b.create_line(
                4 * k, 8 * k, 7 * k, 11 * k, 12 * k, 5 * k,
                fill=c["background"], width=max(2, px(2)), capstyle="butt", joinstyle="miter",
            )  # fmt: skip
        else:
            edge = c["text3"] if self.hover else c["border_control"]
            b.create_rectangle(0, 0, s, s, fill=c["background"], outline=edge)


class Switch(tk.Canvas):
    """An on/off switch (components.md section 9): a 34x18 track with a 12 px square thumb.
    On is neutral (a --text1 track), like a checked box: yellow isn't a state."""

    def __init__(self, parent, t: Theme, on=False, command=None, bg="background", enabled=True):
        self.w, self.h = px(34), px(18)
        super().__init__(
            parent, width=self.w, height=self.h, bg=t.c[bg], bd=0, takefocus=1,
            highlightthickness=1, highlightbackground=t.c[bg], highlightcolor=t.c["accent"],
        )  # fmt: skip
        self.t, self.command, self.on, self.enabled, self.hover = t, command, on, enabled, False
        self.bind("<Button-1>", lambda _e: self.toggle())
        self.bind("<space>", lambda _e: self.toggle())
        self.bind("<Return>", lambda _e: self.toggle())
        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self._paint()

    def set(self, on: bool, enabled: bool | None = None) -> None:
        self.on = on
        if enabled is not None:
            self.enabled = enabled
        self._paint()

    def toggle(self) -> None:
        if self.enabled and self.command:
            self.command()  # the owner flips it once the change is made

    def _set_hover(self, on: bool) -> None:
        self.hover = on
        self._paint()

    def _paint(self) -> None:
        c, w, h = self.t.c, self.w, self.h
        self.delete("all")
        self.configure(cursor="hand2" if self.enabled else "arrow")
        if self.on:
            track, edge = (c["text1"], c["text1"]) if self.enabled else (c["text4"], c["text4"])
            thumb = c["background"] if self.enabled else c["surface1"]
        else:
            fill = "surface3" if self.hover and self.enabled else "surface2"
            track = c[fill] if self.enabled else c["surface1"]
            edge = c["border_visible"] if self.enabled else c["border"]
            thumb = c["text3"] if self.enabled else c["text4"]
        self.create_rectangle(0, 0, w - 1, h - 1, fill=track, outline=edge)
        size, inset = px(12), (h - px(12)) // 2
        x = w - inset - size if self.on else inset
        self.create_rectangle(x, inset, x + size - 1, inset + size - 1, fill=thumb, outline="")


class Readout(tk.Frame):
    """Silk-screen label, big mono value, small unit, one sub-line."""

    def __init__(self, parent, t: Theme, title: str, swatch_key: str | None = None):
        super().__init__(
            parent,
            bg=t.c["surface1"],
            highlightthickness=1,
            highlightbackground=t.c["border"],
            padx=sp("md"),
            pady=sp("sm_plus"),
        )
        self.t = t
        head = frame(self, t, "surface1")
        head.pack(fill="x")
        self.swatch = None
        if swatch_key:
            self.swatch = swatch(head, t, swatch_key)
            self.swatch.pack(side="left", padx=(0, sp("sm")))
        self.title = silk(head, t, title, bg="surface1", anchor="w", justify="left")
        self.title.pack(side="left")
        row = frame(self, t, "surface1")
        row.pack(fill="x", pady=(sp("sm"), 0))
        self.value = label(row, t, "---", font="readout", fg="text3", bg="surface1")
        self.value.pack(side="left")
        self.unit = label(row, t, "", font="mono_sm", fg="text3", bg="surface1")
        self.unit.pack(
            side="left",
            padx=(sp("xs"), 0),
            anchor="s",
            pady=(0, baseline_gap(t, "readout", "mono_sm")),
        )
        self.sub = label(
            self, t, "", font="mono_xs", fg="text3", bg="surface1", anchor="w", justify="left"
        )
        self.sub.pack(fill="x", pady=(sp("sm"), 0))
        self.bind("<Configure>", self._wrap)

    def _wrap(self, e) -> None:
        room = max(60, e.width - 2 * sp("md") - 2)
        self.sub.configure(wraplength=room)
        self.title.configure(wraplength=room - (px(8) + sp("sm") if self.swatch else 0))
        self._fit(e.width)

    def _fit(self, width: int | None = None) -> None:
        """Step the value down a size when it and its unit would not fit the tile."""
        f = self.t.fonts
        width = width or self.winfo_width()
        if width <= 1:
            return
        room = width - 2 * sp("md") - 2
        text, unit = self.value.cget("text"), self.unit.cget("text")
        need = f["readout"].measure(text) + sp("xs") + f["mono_sm"].measure(unit)
        self.value.configure(font=f["readout"] if need <= room else f["readout_sm"])

    def set(
        self, value: str | None, unit: str = "", sub: str = "", title: str | None = None
    ) -> None:
        if title:
            set_silk(self.title, title)
        empty = value is None
        self.value.configure(
            text="---" if empty else value, fg=self.t.c["text3" if empty else "text1"]
        )
        self.unit.configure(text=unit, fg=self.t.c["text3"])
        # a number and its unit never wrap apart: "median 2.08 ms" (design audit S4-07)
        sub = "".join(p.replace(" ", NBSP) if num else p for p, num in number_runs(sub))
        self.sub.configure(text=sub)
        self._fit()


class RichText(tk.Text):
    """Wrapping prose with every number (and its unit) set in Plex Mono.

    Grows to as many lines as the text needs at the current width.
    """

    def __init__(
        self,
        parent,
        t: Theme,
        text: str = "",
        font="body_sm",
        mono="mono_sm",
        fg="text2",
        mono_fg="text1",
        bg="surface1",
    ):
        super().__init__(
            parent, height=1, width=1, wrap="word", bd=0, padx=0, pady=0, relief="flat",
            highlightthickness=0, bg=t.c[bg], fg=t.c[fg], font=t.fonts[font], cursor="arrow",
            takefocus=0, spacing1=0, spacing2=sp("2xs"), spacing3=0, exportselection=False,
            selectbackground=t.c["surface2"], selectforeground=t.c["text1"],
            inactiveselectbackground=t.c["surface2"], insertwidth=0,
        )  # fmt: skip
        self.tag_configure("num", font=t.fonts[mono], foreground=t.c[mono_fg])
        self.bind("<Configure>", lambda _e: self._fit())
        self.set(text)

    def set(self, text: str) -> None:
        self.configure(state="normal")
        self.delete("1.0", "end")
        for part, is_num in number_runs(text):
            # a number and its unit never wrap apart: "2.25 ms" keeps a no-break space
            self.insert(
                "end", part.replace(" ", NBSP) if is_num else part, ("num",) if is_num else ()
            )
        self.configure(state="disabled")
        self._fit()

    def _fit(self) -> None:
        try:
            n = self.count("1.0", "end", "update", "displaylines")
        except tk.TclError:
            return
        if isinstance(n, tuple):
            n = n[0]
        n = max(1, n or 1)
        # height counts lines at the font's line height; the gap between wrapped lines
        # (spacing2) comes on top, so add enough lines to cover it or the last one is cut
        gap = int(self.cget("spacing2")) * (n - 1)
        line = tkfont.Font(font=self.cget("font")).metrics("linespace") or 1
        n += -(-gap // line)
        if int(self.cget("height")) != n:
            self.configure(height=n)


class SplitBar(tk.Canvas):
    """Where the frames went: GPU cyan, CPU magenta, waiting grey."""

    def __init__(self, parent, t: Theme, bg="surface1"):
        self.h = px(8)
        super().__init__(parent, width=1, height=self.h, bg=t.c[bg], highlightthickness=0, bd=0)
        self.t, self.parts = t, (0.0, 0.0, 0.0)
        self.bind("<Configure>", lambda _e: self.draw())

    def set(self, gpu: float, cpu: float, wait: float) -> None:
        self.parts = (gpu, cpu, wait)
        self.draw()

    def draw(self) -> None:
        self.delete("all")
        w, total = self.winfo_width(), sum(self.parts)
        if w <= 1:
            return
        if total <= 0:
            self.create_rectangle(0, 0, w, self.h, fill=self.t.c["surface2"], width=0)
            return
        x = 0.0
        for share, key in zip(self.parts, ("ch2", "ch3", "text4"), strict=True):
            seg = w * share / total
            if seg >= 0.5:
                self.create_rectangle(x, 0, x + seg - 1, self.h, fill=self.t.c[key], width=0)
            x += seg


class DeltaBar(tk.Canvas):
    """A diverging bar: right for better, left for worse, full width at `span` percent."""

    def __init__(
        self,
        parent,
        t: Theme,
        change: float | None,
        status: str,
        bg="surface1",
        width=160,
        span=25.0,
    ):
        self.h = px(10)
        super().__init__(
            parent, width=px(width), height=self.h, bg=t.c[bg], highlightthickness=0, bd=0
        )
        self.t, self.change, self.status, self.span, self.bgkey = t, change, status, span, bg
        self.bind("<Configure>", lambda _e: self.draw())

    def set_bg(self, key: str) -> None:
        """Follow the row it sits in (hover): the track is mixed into the background."""
        self.bgkey = key
        self.configure(bg=self.t.c[key])
        self.draw()

    def draw(self) -> None:
        self.delete("all")
        c = self.t.c
        w, h = self.winfo_width(), self.h
        mid = w // 2
        top, bottom = px(1), h - px(1)
        # the track shows the full scale, so a short bar reads as a small change
        self.create_rectangle(
            0, top, w, bottom, fill=mix(c["surface2"], c[self.bgkey], 0.6), width=0
        )
        if self.change is not None:
            key = {"better": "success", "worse": "warning"}.get(self.status, "text4")
            fill = mix(c[key], c[self.bgkey], 0.55) if key != "text4" else c["text4"]
            half = (w / 2 - 1) * min(1.0, abs(self.change) / self.span)
            if half >= 1:
                if self.status in ("better", "worse"):
                    right = self.status == "better"
                else:
                    right = self.change > 0
                left = mid if right else mid - half
                self.create_rectangle(left, top, left + half, bottom, fill=fill, width=0)
        self.create_line(mid, 0, mid, h, fill=c["text4"])


def nice_div(peak_ms: float) -> float:
    """ms per division so that 4 divisions show the trace with a little headroom.

    Steps between 2.5 and 5 matter: a CS2 run peaking near 9 ms would otherwise get a
    20 ms screen and sit in its bottom quarter.
    """
    for step in (0.25, 0.5, 1, 1.5, 2, 2.5, 3, 4, 5, 7.5, 10, 15, 20, 25, 50, 100, 250):
        if step * 4 >= peak_ms * 1.15:
            return step
    return 250.0


def nice_fps_div(peak_fps: float) -> float:
    """FPS per division so that 4 divisions show the frame rate with the same headroom as the
    frame-time screen. Only steps whose labels read at a glance (200, 400, 600), not 175 or
    350: a 144 FPS cap gets a 200 FPS screen, a 540 FPS peak an 800 FPS one."""
    steps = (5, 10, 15, 20, 25, 30, 40, 50, 60, 75, 100, 125, 150, 200, 250, 300, 400, 500,
             750, 1000, 1500, 2000, 2500)  # fmt: skip
    for step in steps:
        if step * 4 >= peak_fps * 1.15:
            return step
    return 2500.0


def nice_time_step(duration_s: float) -> float:
    """Seconds between time labels: at most six labels across."""
    for step in (1, 2, 5, 10, 15, 20, 30, 60, 120, 300, 600):
        if duration_s / step <= 6:
            return step
    return 600.0


def _fmt_num(v: float) -> str:
    return f"{v:g}"


def _robust_max(values: list[float | None]) -> float:
    """A series' top without its top 1% of buckets, like the band's (one spike can't squash
    the rest)."""
    vs = sorted(v for v in values if v is not None)
    return vs[min(len(vs) - 1, int(len(vs) * 0.99))] if vs else 0.0


class Scope(tk.Canvas):
    """The frame screen. Dark in both modes.

    Two panes over one time axis (a split screen), each on its own scale so both stay
    readable: FPS on top (frames per second in each moment, 1000 / CH1 in effect) and frame
    time below. Hiding FPS gives frame time the whole screen again.
    FPS: the frame-rate line, in CH1's color because it is CH1's signal; no band, no bloom.
    CH1 frame time: 5th to 95th percentile band plus the median line.
    CH2 GPU busy and CH3 CPU busy: medians. Hitches: a dashed marker down both panes and a
    tick in the frame-time pane.
    Compare view: a second capture drawn underneath in both panes as the stored reference
    (REF, neutral). Vertical divisions sit at half the labelled time step, so labels land on
    lines.
    """

    GAP = 16  # between the panes, on the 8 px grid: the FPS pane's 0 and "4 ms" never touch
    SPLIT_EXTRA = 128  # what the FPS pane adds: 184 + 128 = two 128 px panes of 4 × 32 px

    def __init__(self, parent, t: Theme, height=200):
        super().__init__(parent, height=px(height), bg=t.c["screen"], highlightthickness=0, bd=0)
        self.t = t
        # plot margins: the left grows to the widest label, never under 46 px (components.md 28)
        self.L, self.R, self.T, self.B = px(46), sp("sm_plus"), sp("md"), sp("lg")
        self.trace: Trace | None = None
        self.ref: Trace | None = None
        self.channels = {"fps": True, "ch1": True, "ch2": True, "ch3": True}
        self.heights = (px(height), px(height + self.SPLIT_EXTRA))  # frame time alone, split
        self.configure(height=self.heights[1])
        self.message = "NO CAPTURE SELECTED"
        self.bind("<Configure>", lambda _e: self.draw())

    def show(self, trace: Trace | None, message: str = "", ref: Trace | None = None) -> None:
        self.trace, self.ref, self.message = trace, ref, message
        self.draw()

    def toggle(self, channel: str) -> bool:
        self.channels[channel] = not self.channels[channel]
        if channel == "fps":  # the FPS pane brings its own height: frame time keeps its size
            self.configure(height=self.heights[1 if self.channels["fps"] else 0])
        self.draw()
        return self.channels[channel]

    def has(self, channel: str) -> bool:
        """Whether the shown capture has data for a channel (CH2/CH3 need busy columns)."""
        tr = self.trace
        if tr is None:
            return True
        values = {"fps": tr.p50, "ch1": tr.p50, "ch2": tr.gpu, "ch3": tr.cpu}[channel]
        return any(v is not None for v in values)

    @property
    def split(self) -> bool:
        return self.channels["fps"]

    def peak_ms(self) -> float:
        """What the frame-time pane has to show: only the channels that are on. With CH1
        hidden, GPU and CPU busy get the whole pane instead of the bottom fifth of a screen
        sized for a band that isn't drawn. REF is a median line, so its median sets its part."""
        tr, ref = self.trace, self.ref
        peaks = []
        if tr is not None:
            if self.channels["ch1"]:
                peaks.append(tr.peak_ms())
            for key, values in (("ch2", tr.gpu), ("ch3", tr.cpu)):
                if self.channels[key]:
                    peaks.append(_robust_max(values))
            if not any(peaks):  # every ms channel off: keep the screen CH1 would have
                peaks.append(tr.peak_ms())
        if ref is not None:
            peaks.append(max((v for v in ref.p50 if v is not None), default=0.0))
        return max(peaks, default=0.0) or 4.0

    def scale(self) -> tuple[float, float, float]:
        """(ms per division, seconds per division, seconds across) for the caption."""
        tr, ref = self.trace, self.ref
        dur = max((x.duration_s for x in (tr, ref) if x), default=100.0)
        return nice_div(self.peak_ms()), nice_time_step(dur) / 2, dur

    def fps_div(self) -> float:
        """FPS per division: A and B share one FPS scale, like they share one ms scale."""
        peak = max((x.peak_fps() for x in (self.trace, self.ref) if x), default=0.0)
        return nice_fps_div(peak or 100.0)

    def scale_text(self) -> str:
        if self.trace is None:
            return ""
        div, tdiv, dur = self.scale()
        fps = f"{_fmt_num(self.fps_div())} FPS/div · " if self.split else ""
        return f"{fps}{_fmt_num(div)} ms/div · {_fmt_num(tdiv)} s/div · {dur:.1f} s"

    def panes(self, y0: float, y1: float) -> tuple[tuple[float, float] | None, tuple[float, float]]:
        """(FPS pane, frame-time pane) as (top, bottom) rows; no FPS pane when it's hidden."""
        if not self.split:
            return None, (y0, y1)
        half = (y1 - y0 - px(self.GAP)) / 2
        return (y0, y0 + half), (y1 - half, y1)

    def _axis_labels(self) -> tuple[list[str], list[str]]:
        """Left-axis labels, top to bottom: the FPS pane's (empty when hidden) and frame time's.
        The top one carries the unit."""
        div = self.scale()[0]
        ms = [_fmt_num(div * (4 - j)) + (" ms" if j == 0 else "") for j in range(5)]
        if not self.split:
            return [], ms
        fdiv = self.fps_div()
        return [_fmt_num(fdiv * (4 - j)) + (" FPS" if j == 0 else "") for j in range(5)], ms

    def _graticule(self, xs: list[float], x0: float, x1: float, top: float, bottom: float,
                   tick: str, empty: bool) -> None:  # fmt: skip
        """One pane: 4 divisions down, the given lines across, minor ticks on the centre."""
        c = self.t.c
        ph = bottom - top
        for x in xs:
            self.create_line(x, top, x, bottom, fill=c["graticule"])
        for j in range(5):
            y = top + ph * j / 4
            self.create_line(x0, y, x1, y, fill=c["graticule"])
        ym = top + ph / 2  # minor ticks on the centre lines, five per division
        for k in range(1, 50):
            x = x0 + (x1 - x0) * k / 50
            self.create_line(x, ym - px(2), x, ym + px(3), fill=tick)
        if empty:  # the empty screen has a vertical centre line too
            xm = (x0 + x1) / 2
            for k in range(1, 20):
                y = top + ph * k / 20
                self.create_line(xm - px(2), y, xm + px(3), y, fill=tick)

    def draw(self) -> None:
        self.delete("all")
        c, f = self.t.c, self.t.fonts
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 40:
            return
        tr, ref = self.trace, self.ref
        fps_labels, ms_labels = self._axis_labels() if tr else ([], [])
        widest = max((f["mono_xs"].measure(s) for s in fps_labels + ms_labels), default=0)
        left = max(self.L, widest + sp("sm_plus"))  # "1000 FPS" is wider than "250 ms"
        x0, x1, y0, y1 = left, w - self.R, self.T, h - self.B
        pw = x1 - x0
        fpane, (ft0, ft1) = self.panes(y0, y1)
        div, tdiv, dur = self.scale()
        full = div * 4
        tick = mix(c["screen_text"], c["screen"], 0.45)

        # graticule: 4 divisions down each pane; across, one line per half time step
        if tr:  # no sliver of a division at the right edge
            n = math.ceil(dur / tdiv)
            xs = [x0 + pw * k * tdiv / dur for k in range(n) if k * tdiv < dur - 0.3 * tdiv]
            xs.append(x1)
        else:
            xs = [x0 + pw * i / 10 for i in range(11)]
        for top, bottom in [p for p in (fpane, (ft0, ft1)) if p]:
            self._graticule(xs, x0, x1, top, bottom, tick, empty=not tr)

        if not tr:
            if self.message:
                tid = self.create_text(
                    (x0 + x1) / 2, (y0 + y1) / 2, text=self.message, fill=c["screen_text"],
                    font=f["mono_sm"],
                )  # fmt: skip
                bx = self.bbox(tid)
                if bx:
                    bg = self.create_rectangle(
                        bx[0] - sp("sm"), bx[1] - sp("xs"), bx[2] + sp("sm"), bx[3] + sp("xs"),
                        fill=c["screen"], width=0,
                    )  # fmt: skip
                    self.tag_lower(bg, tid)
            return

        # axis labels: each pane its own, the time axis once under both
        for labels, pane in ((fps_labels, fpane), (ms_labels, (ft0, ft1))):
            if pane is None:
                continue
            top, bottom = pane
            for j, text in enumerate(labels):
                self.create_text(
                    x0 - sp("sm"), top + (bottom - top) * j / 4, text=text, anchor="e",
                    fill=c["screen_text"], font=f["mono_xs"],
                )  # fmt: skip
        step = tdiv * 2
        k = 0
        while k * step <= dur + 1e-9:
            x = x0 + pw * (k * step) / dur
            if k == 0 or x < x1 - px(18):
                self.create_text(
                    x, y1 + sp("sm"), text=_fmt_num(k * step) + (" s" if k == 0 else ""),
                    anchor="n" if k else "nw", fill=c["screen_text"], font=f["mono_xs"],
                )  # fmt: skip
            k += 1

        def X(i: int, of: Trace = tr) -> float:
            # each capture on its own seconds; the axis spans the longer one
            return x0 + pw * ((i + 0.5) / of.buckets * of.duration_s) / dur

        def Y(v: float) -> float:
            return ft1 - (ft1 - ft0) * min(v, full) / full

        def polyline(values, color, width, of: Trace = tr, y=Y):
            seg: list[float] = []
            for i, v in enumerate(values):
                if v is None:
                    if len(seg) >= 4:
                        self.create_line(
                            *seg, fill=color, width=width, capstyle="butt", joinstyle="miter"
                        )
                    seg = []
                    continue
                seg += [X(i, of), y(v)]
            if len(seg) >= 4:
                self.create_line(*seg, fill=color, width=width, capstyle="butt", joinstyle="miter")

        line = max(2, px(2))
        # layers, bottom to top: hitch markers (down both panes), FPS pane (REF, then the
        # line), CH1 band, CH3, CH2, REF, CH1 median, hitch ticks
        if self.channels["ch1"]:
            # every hitch gets an orange marker: a dashed line down the screen while there are
            # few; a short tick on the top edge (a rug) when there are many, so a hitchy run
            # reads as an orange strip instead of hatching the trace
            dash = mix(c["hitch"], c["screen"], 0.7)
            rug = len(tr.hitches) > HITCH_TICKS
            for t_s, _ms in tr.hitches:
                x = x0 + pw * min(t_s, dur) / dur
                if rug:
                    self.create_line(x, y0, x, y0 + px(6), fill=c["hitch"], width=1)
                else:
                    self.create_line(x, y0, x, y1, fill=dash, dash=(px(3), px(3)))
        if fpane is not None:
            top, bottom = fpane
            ffull = self.fps_div() * 4

            def FY(v: float) -> float:
                return bottom - (bottom - top) * min(v, ffull) / ffull

            if ref is not None:
                polyline(ref.fps_line(), c["ref"], line, of=ref, y=FY)
            polyline(tr.fps_line(), c["ch1"], line, y=FY)
        if self.channels["ch1"]:
            up = [(X(i), Y(v)) for i, v in enumerate(tr.p95) if v is not None]
            dn = [(X(i), Y(v)) for i, v in reversed(list(enumerate(tr.p5))) if v is not None]
            if len(up) > 1:
                self.create_polygon(
                    *[p for xy in up + dn for p in xy],
                    fill=mix(c["ch1"], c["screen"], 0.18),
                    outline="",
                )
        if self.channels["ch3"]:
            polyline(tr.cpu, c["ch3"], px(1))
        if self.channels["ch2"]:
            polyline(tr.gpu, c["ch2"], px(1))
        if ref is not None:  # over B's band, under B's line: where they differ, both show
            polyline(ref.p50, c["ref"], line, of=ref)
        if self.channels["ch1"]:
            polyline(tr.p50, mix(c["ch1"], c["screen"], 0.35), line * 2)  # phosphor bloom
            polyline(tr.p50, c["ch1"], line)
            # a hitch rises from the median at its moment to its value: the worst ones get a
            # tick (dimmed CH1, the worst of all at full CH1 by its label), every one keeps its
            # dashed marker. Off the top of the pane, a tick ends in a caret
            worst = sorted(tr.hitches, key=lambda hh: hh[1], reverse=True)[:HITCH_TICKS]
            for n, (t_s, ms) in enumerate(reversed(worst)):
                x = x0 + pw * min(t_s, dur) / dur
                i = min(tr.buckets - 1, max(0, int(t_s / tr.duration_s * tr.buckets)))
                foot = tr.p50[i] if tr.p50[i] is not None else ms
                top = Y(ms)
                color = c["ch1"] if n == len(worst) - 1 else mix(c["ch1"], c["screen"], 0.5)
                self.create_line(x, Y(foot), x, top, fill=color, width=px(1), capstyle="butt")
                if ms > full:
                    a = px(3)
                    self.create_polygon(x - a, ft0 + a, x + a, ft0 + a, x, ft0, fill=color,
                                        width=0)  # fmt: skip
            if tr.hitches:
                t_s, ms = max(tr.hitches, key=lambda hh: hh[1])
                x = x0 + pw * min(t_s, dur) / dur
                right = x < x1 - px(140)
                tid = self.create_text(
                    x + sp("sm") if right else x - sp("sm"), ft0 + sp("2xs"),
                    text=f"{ms:.1f} ms @ {t_s:.1f} s", anchor="nw" if right else "ne",
                    fill=c["hitch"], font=f["mono_xs"],
                )  # fmt: skip
                bx = self.bbox(tid)
                if bx:
                    bg = self.create_rectangle(
                        bx[0] - sp("xs"), bx[1], bx[2] + sp("xs"), bx[3], fill=c["screen"], width=0
                    )
                    self.tag_lower(bg, tid)


class Tabs(tk.Frame):
    """Underline tabs with silk-screen labels."""

    def __init__(self, parent, t: Theme, names: list[str], command: Callable[[str], None]):
        super().__init__(parent, bg=t.c["background"])
        self.t, self.command, self.tabs, self.disabled = t, command, {}, set()
        self.rings: dict[str, tk.Frame] = {}
        self.current, self.hover = names[0], None
        self.names = names
        row = frame(self, t)
        row.pack(fill="x")
        above, under = CONTROL["tab"]
        for name in names:
            cell = frame(row, t)
            cell.pack(side="left", padx=(0, sp("lg")))
            # a tab takes focus (Tab), shown by a 1 px accent ring that replaces 1 px of padding.
            # The ring is a frame's: Tk on Windows doesn't draw a label's highlight ring
            ring = tk.Frame(
                cell,
                bg=t.c["background"],
                cursor="hand2",
                takefocus=1,
                highlightthickness=1,
                highlightbackground=t.c["background"],
                highlightcolor=t.c["accent"],
            )
            ring.pack(pady=(px(above) - 1, px(under) - 1))
            lab = silk(ring, t, name, cursor="hand2")
            lab.pack()
            bar = tk.Frame(cell, height=px(2), bg=t.c["background"])
            bar.pack(fill="x")
            for w in (ring, lab):
                w.bind("<Button-1>", lambda _e, n=name: self.select(n))
                w.bind("<Enter>", lambda _e, n=name: self._hover(n))
                w.bind("<Leave>", lambda _e: self._hover(None))
            ring.bind("<Left>", lambda _e: self._key(-1))
            ring.bind("<Right>", lambda _e: self._key(1))
            ring.bind("<space>", lambda _e, n=name: self.select(n))
            ring.bind("<Return>", lambda _e, n=name: self.select(n))
            self.tabs[name] = (lab, bar)
            self.rings[name] = ring
        self.extra = frame(row, t)
        self.extra.pack(side="right")
        rule(self, t).pack(fill="x")
        self._paint()

    def select(self, name: str, notify=True) -> None:
        if name in self.disabled:
            return
        self.current = name
        self._paint()
        if notify:
            self.command(name)

    def cycle(self, step: int) -> None:
        """Next or previous enabled tab (Ctrl+Tab)."""
        names = [n for n in self.names if n not in self.disabled]
        if self.current in names:
            self.select(names[(names.index(self.current) + step) % len(names)])

    def _key(self, step: int) -> str:
        """← and → on a focused tab: select the next enabled tab and keep focus on it."""
        self.cycle(step)
        self.rings[self.current].focus_set()
        return "break"

    def set_disabled(self, name: str, disabled: bool) -> None:
        (self.disabled.add if disabled else self.disabled.discard)(name)
        self._paint()

    def _hover(self, name: str | None) -> None:
        self.hover = name
        self._paint()

    def _paint(self) -> None:
        c = self.t.c
        for name, (lab, bar) in self.tabs.items():
            on = name == self.current
            if on:
                fg = "text1"
            elif name in self.disabled:
                fg = "text4"
            else:
                fg = "text2" if name == self.hover else "text3"
            cursor = "arrow" if name in self.disabled else "hand2"
            lab.configure(fg=c[fg], cursor=cursor)
            self.rings[name].configure(cursor=cursor, takefocus=0 if name in self.disabled else 1)
            bar.configure(bg=c["text1"] if on else c["background"])  # neutral: the label says


class ThinScrollbar(tk.Canvas):
    """A 6 px scrollbar: a flat thumb, no arrows, drawn only when there is more to see.

    Takes the same set(lo, hi) calls as a Tk scrollbar and calls command("moveto", f).
    """

    def __init__(self, parent, t: Theme, command: Callable, bg="background", width=6):
        super().__init__(parent, width=px(width), bg=t.c[bg], highlightthickness=0, bd=0)
        self.t, self.command = t, command
        self.lo, self.hi = 0.0, 1.0
        self.grab: float | None = None
        self.hot = False
        self.bind("<Configure>", lambda _e: self.draw())
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", lambda _e: self._release())
        self.bind("<Enter>", lambda _e: self._set_hot(True))
        self.bind("<Leave>", lambda _e: self._set_hot(False))

    @property
    def needed(self) -> bool:
        return not (self.lo <= 0.0 and self.hi >= 1.0)

    def set(self, lo, hi) -> None:
        self.lo, self.hi = float(lo), float(hi)
        self.draw()

    def _thumb(self) -> tuple[float, float]:
        h = self.winfo_height()
        size = max(px(24), (self.hi - self.lo) * h)
        top = self.lo * h if self.hi < 1.0 else h - size
        return min(top, h - size), min(top, h - size) + size

    def draw(self) -> None:
        self.delete("all")
        if not self.needed:
            return
        top, bottom = self._thumb()
        key = "text4" if self.hot or self.grab is not None else "surface3"
        self.create_rectangle(0, top, self.winfo_width(), bottom, fill=self.t.c[key], width=0)

    def _set_hot(self, on: bool) -> None:
        self.hot = on
        self.draw()

    def _press(self, e) -> None:
        if not self.needed:
            return
        top, bottom = self._thumb()
        if not top <= e.y <= bottom:  # jump so the thumb centres on the click
            span = (self.hi - self.lo) * self.winfo_height()
            self.command("moveto", (e.y - span / 2) / max(1, self.winfo_height()))
            top, _ = self._thumb()
        self.grab = e.y - top
        self.draw()

    def _drag(self, e) -> None:
        if self.grab is not None:
            self.command("moveto", (e.y - self.grab) / max(1, self.winfo_height()))

    def _release(self) -> None:
        self.grab = None
        self.draw()


def wheel_steps(event) -> int:
    """Scroll units for one mouse-wheel event (Windows deltas of 120, X11 buttons 4/5)."""
    if getattr(event, "num", None) == 4:
        return -1
    if getattr(event, "num", None) == 5:
        return 1
    d = getattr(event, "delta", 0)
    return int(-d / 120) or (-1 if d > 0 else 1 if d < 0 else 0)


class ScrollFrame(tk.Frame):
    """A vertically scrolling frame; .inner is where children go.

    The thin scrollbar always keeps its gutter, so the content's right edge does not move
    when the page gets long enough to scroll.
    """

    def __init__(self, parent, t: Theme, bg="background"):
        super().__init__(parent, bg=t.c[bg])
        self.canvas = tk.Canvas(
            self, bg=t.c[bg], highlightthickness=0, bd=0, yscrollincrement=px(24)
        )
        self.bar = ThinScrollbar(self, t, self.canvas.yview, bg=bg)
        self.inner = tk.Frame(self.canvas, bg=t.c[bg])
        self.window = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.bar.pack(side="right", fill="y", padx=(sp("sm"), 0))
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner.bind("<Configure>", lambda _e: self._resize())
        self.canvas.bind(
            "<Configure>",
            lambda e: (self.canvas.itemconfigure(self.window, width=e.width), self._resize()),
        )
        for w in (self.canvas, self.inner):
            w.bind("<Enter>", lambda _e: self._wheel(True))
            w.bind("<Leave>", lambda _e: self._wheel(False))

    def _resize(self) -> None:
        bbox = self.canvas.bbox("all")
        if bbox:
            # never scroll above the top, and never past the content
            h = max(bbox[3], self.canvas.winfo_height())
            self.canvas.configure(scrollregion=(0, 0, bbox[2], h))

    def scroll(self, units: int) -> None:
        if self.bar.needed and units:
            self.canvas.yview_scroll(units * 2, "units")

    def _wheel(self, on: bool) -> None:
        if on:
            self.bind_all("<MouseWheel>", lambda e: self.scroll(wheel_steps(e)))
            self.bind_all("<Button-4>", lambda e: self.scroll(wheel_steps(e)))
            self.bind_all("<Button-5>", lambda e: self.scroll(wheel_steps(e)))
        else:
            for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                self.unbind_all(seq)

    def to_top(self) -> None:
        self.canvas.yview_moveto(0)


def placeholder(
    entry: tk.Widget, t: Theme, variable: tk.StringVar, text: str, bg="background",
    font="mono_sm",
):  # fmt: skip
    """Quiet hint text inside an empty entry; it hides while the entry has focus or a value.
    Its font matches the field's: mono for names and numbers, Sans for the user's words."""
    hint = tk.Label(
        entry, text=text, font=t.fonts[font], fg=t.c["text3"], bg=t.c[bg], bd=0,
        padx=0, pady=0, cursor="xterm",
    )  # fmt: skip

    def update(*_) -> None:
        try:
            focused = entry.focus_get() is entry
        except (KeyError, tk.TclError):
            focused = False
        if variable.get() or focused:
            hint.place_forget()
        else:
            hint.place(x=px(CONTROL["field"][0]) + 1, rely=0.5, anchor="w")  # where text starts

    def focus(_e=None) -> None:
        entry.focus_set()

    hint.bind("<Button-1>", focus)
    entry.bind("<FocusIn>", update, add="+")
    entry.bind("<FocusOut>", update, add="+")
    trace_id = variable.trace_add("write", update)

    def untrace(event) -> None:
        if event.widget is entry:
            try:
                variable.trace_remove("write", trace_id)
            except tk.TclError:
                pass

    entry.bind("<Destroy>", untrace, add="+")
    update()
    return hint


def wordmark(parent, t: Theme, bg="background", size=22) -> tk.Frame:
    """The trace-shaped glyph plus the name, both text1: the glyph names the product, it isn't
    the measurement, so it doesn't take the trace's yellow (design decision A)."""
    f = frame(parent, t, bg)
    size = px(size)
    glyph = tk.Canvas(
        f, width=size, height=math.ceil(size * 14 / 22), bg=t.c[bg], highlightthickness=0, bd=0
    )
    s = size / 22
    glyph.create_line(
        0, 11 * s, 6 * s, 11 * s, 8 * s, 2 * s, 10 * s, 12 * s, 12 * s, 7 * s, 22 * s, 7 * s,
        fill=t.c["text1"], width=max(2, px(2)), capstyle="butt", joinstyle="miter",
    )  # fmt: skip
    glyph.pack(side="left", padx=(0, sp("sm")))
    label(f, t, "Frametrace", font="wordmark", bg=bg).pack(side="left")
    return f
