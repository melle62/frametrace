"""The quick system test (any OS with a fake clock; a short real run on Windows)."""

from __future__ import annotations

import math
import sys

import pytest

from frametrace import systest


class FakeClock:
    """Time moves only when the test sleeps, waits or works."""

    def __init__(self, sleep_extra_ms=0.1, wake_late_us=50.0, work_ms=1.0):
        self.t = 100.0
        self.sleep_extra_ms, self.wake_late_us, self.work_ms = sleep_extra_ms, wake_late_us, work_ms
        self.periods = []

    def now(self):
        return self.t

    def begin(self):
        self.periods.append("begin")

    def end(self):
        self.periods.append("end")

    def sleep_ms(self, ms):
        self.t += (ms + self.sleep_extra_ms) / 1000

    def wait_until(self, t):
        self.t = max(self.t, t) + self.wake_late_us / 1e6

    def work(self, units):
        assert units == systest.WORK_UNITS
        self.t += self.work_ms / 1000


def run(clock, seconds=2.0):
    return systest.measure(clock, seconds, work_fn=clock.work)


def test_measure_reads_each_mechanism():
    clock = FakeClock(sleep_extra_ms=0.25, wake_late_us=40, work_ms=1.5)
    got = run(clock)
    m = got["metrics"]
    assert m["sleep_mean"] == pytest.approx(1.25) and m["sleep_p99"] == pytest.approx(1.25)
    assert m["wake_p50"] == pytest.approx(40, abs=0.01) and m["wake_p99"] == pytest.approx(
        40, abs=0.01
    )
    assert m["work_p50"] == pytest.approx(1.5)
    assert m["pace_p99"] == pytest.approx(0.04, abs=1e-4)  # wakes 40 µs after each deadline
    assert got["samples"]["frames"] == pytest.approx(240, abs=2)  # half of 2 s at 240 Hz
    assert clock.periods == ["begin", "end"]  # the 1 ms request is always given back


def test_a_stalled_frame_restarts_the_schedule():
    clock = FakeClock(work_ms=10.0)  # longer than a 240 Hz frame: every frame starts late
    m = run(clock)["metrics"]
    assert m["pace_p99"] < 20  # resynced, not piling up seconds of delay


def test_percentile():
    assert systest.percentile([3, 1, 2], 50) == 2
    assert systest.percentile([0, 10], 99) == pytest.approx(9.9)
    assert math.isnan(systest.percentile([], 50))


def _runs(**metrics):
    """Runs whose metrics take each value in turn: _runs(wake_p99=[10, 11, 12])."""
    n = len(next(iter(metrics.values())))
    return [{"metrics": {k: v[i] for k, v in metrics.items()}} for i in range(n)]


def test_compare_needs_every_run_to_beat_every_run():
    base = _runs(wake_p99=[60, 62, 64], work_p50=[1.00, 1.02, 1.01], pace_p99=[0.3, 0.5, 0.4])
    tweak = _runs(wake_p99=[40, 41, 45], work_p50=[1.01, 0.99, 1.03], pace_p99=[0.6, 0.7, 0.8])
    rows = {r.key: r for r in systest.compare(base, tweak)}
    assert rows["wake_p99"].verdict == "better" and round(rows["wake_p99"].change) == -34
    assert rows["work_p50"].verdict == "same"  # the ranges overlap
    assert rows["pace_p99"].verdict == "worse"
    assert "sleep_mean" not in rows  # no data, no row
    line = systest.summary_line(list(rows.values()))
    assert line.startswith("Timer wake-up delay, 99th percentile 62 → 41 µs (−34%, better)")
    assert "Frame start delay, 99th percentile 0.400 → 0.700 ms (+75%, worse)" in line
    assert systest.summary_line(systest.compare(base, base)) == "no clear change"


def test_drift_looks_at_the_metrics_that_say_the_pc_changed():
    first = _runs(wake_p99=[60, 61], work_p50=[1.0, 1.01], pace_p99=[0.3, 0.31], sleep_mean=[1, 1])
    again = _runs(wake_p99=[60, 62], work_p50=[1.2, 1.21], pace_p99=[0.3, 0.32], sleep_mean=[2, 2])
    assert systest.drifted(first, again) == ["CPU work per frame, median"]  # not Sleep(1)


def test_describe_and_off_windows():
    text = systest.describe(run(FakeClock()))
    assert text.startswith("Frametrace system test (2 s)")
    assert "Timer wake-up delay, 99th percentile" in text and "µs" in text
    if sys.platform != "win32":
        with pytest.raises(OSError, match="Windows only"):
            systest.run_here(1)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_a_short_real_test_reads_plausible_numbers():
    got = systest.run_process(1.0)
    m = got["metrics"]
    assert 0.5 < m["sleep_mean"] < 40  # 1 ms asked; never 0, never seconds
    assert 0 <= m["wake_p50"] < 20_000
    assert 0 < m["work_p50"] < 50
    assert got["samples"]["frames"] > 10
