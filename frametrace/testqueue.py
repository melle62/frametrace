"""The tweak test queue: benchmark a list of system tweaks one at a time. Stdlib only.

The queue records a baseline, then for each tweak: switches it, waits for a restart when the
tweak needs one, counts the runs the user records of the benchmark, and puts the tweak back.
It ends with the baseline again, so drift over the session shows. Every counted run is
bundled with its step's runs and bound to the first baseline, so the baseline's page ranks
every tweak against it for the user's goal.

This module only decides; the window switches tweaks, records and writes the fields. The
queue is saved in ``%APPDATA%\\Frametrace\\queue.json`` after every step, so it survives a
restart of Windows (or of Frametrace).
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from frametrace import summary, tweaks
from frametrace.tweaks import MISSING, OFF, ON, PENDING, UNKNOWN

QUEUE_PATH = Path(os.environ.get("APPDATA", Path.home())) / "Frametrace" / "queue.json"
RUN_CHOICES = (2, 3, 5)
DEFAULT_RUNS = 3

# what the window has to do next (Queue.todo)
SWITCH, RESTORE, RESTART, FIX, RECORD, NEXT, DONE = (
    "switch", "restore", "restart", "fix", "record", "next", "done",
)  # fmt: skip


@dataclass
class Step:
    kind: str  # "baseline", "tweak" or "again" (the baseline once more, at the end)
    tweak: str | None = None
    target: str | None = None  # the state a tweak step switches it to: on, or off
    runs: list[str] = field(default_factory=list)  # counted capture folders, by name
    switched: bool = False  # the tweak is switched and not yet put back


@dataclass
class Queue:
    runs: int
    benchmark: str
    initial: dict[str, str]  # each tested tweak's state when the queue started
    steps: list[Step]
    skipped: dict[str, str] = field(default_factory=dict)  # tweak id -> why it isn't tested
    at: int = 0
    game: str | None = None  # the exe of the first counted run: every run must be this game
    started: float = 0.0
    held: list[str] = field(default_factory=list)  # tested tweaks Frametrace had switched
    path: Path | None = None

    # --- making, saving, loading ---

    @classmethod
    def plan(
        cls,
        ids: list[str],
        states: dict[str, str],
        runs: int,
        benchmark: str,
        applied: list[str] | tuple[str, ...] = (),
    ) -> Queue:
        """A queue for these tweaks, from their states now. A tweak already on is tested by
        switching it to Windows' default, when that is known. `applied` are the tweaks
        Frametrace had already switched (`Store.applied`): the queue puts those back by
        switching them again, so their saved original stays for Restore."""
        steps, skipped, initial, held = [Step("baseline")], {}, {}, []
        for tid in ids:
            tw = tweaks.get(tid)
            st = states.get(tid, UNKNOWN)
            if st == MISSING:
                skipped[tid] = "not on this PC"
                continue
            if st == PENDING:
                skipped[tid] = "waiting for a restart of Windows"
                continue
            if tid in applied and st not in (ON, OFF):
                skipped[tid] = "switched by Frametrace but neither on nor off: Restore it first"
                continue
            if st == ON:
                if not tw.off_known:
                    skipped[tid] = "already on, and Windows' default for it isn't known"
                    continue
                target = OFF
            else:  # off, custom or unknown: switch it on
                target = ON
            initial[tid] = st
            if tid in applied:
                held.append(tid)
            steps.append(Step("tweak", tid, target))
        steps.append(Step("again"))
        bench = " ".join(benchmark.split())  # as the rail's Benchmark field saves it
        return cls(runs, bench, initial, steps, skipped, started=time.time(), held=held)

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("path")
        return {"version": 1, **d}

    @classmethod
    def from_dict(cls, d: dict, path: Path | None = None) -> Queue:
        steps = [Step(**s) for s in d.get("steps") or []]
        return cls(
            int(d.get("runs") or DEFAULT_RUNS),
            d.get("benchmark") or "",
            dict(d.get("initial") or {}),
            steps,
            dict(d.get("skipped") or {}),
            int(d.get("at") or 0),
            d.get("game"),
            float(d.get("started") or 0),
            list(d.get("held") or []),
            path,
        )

    @classmethod
    def load(cls, path: Path | None = None) -> Queue | None:
        path = path or QUEUE_PATH
        try:
            return cls.from_dict(json.loads(path.read_text(encoding="utf-8")), path)
        except (OSError, ValueError, TypeError, KeyError):
            return None

    def save(self, path: Path | None = None) -> None:
        path = path or self.path or QUEUE_PATH
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=1), encoding="utf-8")
        os.replace(tmp, path)

    def drop(self) -> None:
        """The queue is over: forget it."""
        try:
            (self.path or QUEUE_PATH).unlink()
        except OSError:
            pass

    # --- where it is ---

    @property
    def step(self) -> Step | None:
        return self.steps[self.at] if self.at < len(self.steps) else None

    @property
    def ids(self) -> list[str]:
        return list(self.initial)

    @property
    def tested(self) -> list[Step]:
        return [s for s in self.steps if s.kind == "tweak"]

    @property
    def layer(self) -> str | None:
        """The baseline the steps are bound to: the folder name of its first run."""
        first = self.steps[0].runs if self.steps else []
        return first[0] if first else None

    def put_back(self, tid: str) -> str:
        """How a tested tweak goes back to its state before the queue: Restore, or for a
        tweak Frametrace had already switched, the same switch again (Restore would undo
        that switch too)."""
        if tid in self.held:
            return "on" if self.initial.get(tid) == ON else "off"
        return "restore"

    def expected(self, step: Step | None = None) -> dict[str, str]:
        """The state each tested tweak must be in while this step records."""
        step = step or self.step
        want = dict(self.initial)
        if step is not None and step.kind == "tweak" and step.tweak:
            want[step.tweak] = step.target or ON
        return want

    def mismatch(self, states: dict[str, str], step: Step | None = None) -> list[str]:
        """Tested tweaks that aren't as this step needs them (someone changed one by hand)."""
        out = []
        for tid, want in self.expected(step).items():
            now = states.get(tid, UNKNOWN)
            if now != want and UNKNOWN not in (now, want):
                out.append(tid)
        return out

    def todo(self, states: dict[str, str]) -> tuple[str, object]:
        """What has to happen next: (SWITCH, id), (RESTORE, id), (RESTART, [ids]),
        (FIX, [ids]), (RECORD, None), (NEXT, None) or (DONE, None)."""
        step = self.step
        if step is None:
            return DONE, None
        if step.kind == "tweak":
            if len(step.runs) >= self.runs:
                return (RESTORE, step.tweak) if step.switched else (NEXT, None)
            if not step.switched:
                return SWITCH, step.tweak
        elif len(step.runs) >= self.runs:
            return NEXT, None
        pending = [tid for tid in self.ids if states.get(tid) == PENDING]
        if pending:
            return RESTART, pending
        wrong = self.mismatch(states)
        if wrong:
            return FIX, wrong
        return RECORD, None

    def advance(self) -> None:
        self.at += 1

    # --- counting runs ---

    def check(self, result: dict) -> str | None:
        """Why a capture doesn't count for the step now, or None when it does."""
        step = self.step
        if step is None:
            return "the queue is finished"
        if step.kind == "tweak" and not step.switched:
            return "the tweak isn't switched yet"
        tag = (summary.benchmark(result) or "").casefold().split()
        if tag != self.benchmark.casefold().split():
            got = summary.benchmark(result) or "no benchmark"
            return f"it is tagged {got}; the queue records {self.benchmark}"
        exe = str((result.get("capture") or {}).get("app") or "").lower()
        if self.game and exe != self.game:
            return f"it is {exe or 'another game'}; the queue's runs are {self.game}"
        recorded = (result.get("system") or {}).get("tweaks")
        if not isinstance(recorded, dict):
            return "Frametrace couldn't read the tweaks' states during the run"
        wrong = self.mismatch(recorded)
        if wrong:
            tw = tweaks.get(wrong[0])
            now = tw.word(recorded.get(wrong[0], UNKNOWN))
            want = tw.word(self.expected()[wrong[0]])
            return f"{tw.setting} was {now} during the run; this step needs {want}"
        return None

    def label(self, step: Step) -> str:
        if step.kind == "baseline":
            return "Baseline"
        if step.kind == "again":
            return "Baseline again"
        tw = tweaks.get(step.tweak or "")
        return f"{tw.setting} {tw.word(self.initial.get(tw.id, UNKNOWN))} → {tw.word(step.target)}"

    def add(self, folder: str, result: dict) -> dict:
        """Count a run (check() said yes). Returns the user fields to save in its
        result.json: its step's bundle, the queue's baseline, the step's label, the tag."""
        step = self.step
        assert step is not None
        if self.game is None:
            self.game = str((result.get("capture") or {}).get("app") or "").lower() or None
        step.runs.append(folder)
        return {
            "bundle": step.runs[0],
            "baseline": self.layer or folder,
            "label": self.label(step),
            "benchmark": self.benchmark,
        }

    # --- words for the window ---

    def counts(self) -> tuple[int, int]:
        """(runs counted, runs the whole queue needs)."""
        return sum(len(s.runs) for s in self.steps), self.runs * len(self.steps)

    def instruction(self, action: str, arg, hotkey: str) -> str:
        """One sentence: what the user does now."""
        step = self.step
        if action == DONE:
            n = len(self.tested)
            return f"Done: {n} tweak{'s' if n != 1 else ''} measured against the baseline."
        if step is None:
            return ""
        if action == RECORD:
            n = len(step.runs) + 1
            what = self.label(step)
            return (
                f"Record run `{n}` of `{self.runs}` for {what}: press `{hotkey}` in "
                f"{self.benchmark}."
            )
        if action == RESTART:
            names = ", ".join(tweaks.get(t).setting for t in arg)
            return (
                f"Restart Windows to finish switching {names}. The queue carries on when "
                "Frametrace opens again."
            )
        if action == FIX:
            tw = tweaks.get(arg[0])
            return (
                f"{tw.setting} isn't as the queue left it. Switch it back below, or stop the queue."
            )
        if action == SWITCH:
            return f"Switching {self.label(step)}…"
        if action == RESTORE:
            return f"Putting {tweaks.get(arg).setting} back…"
        return ""
