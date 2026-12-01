"""The tweak test queue's decisions (any OS): plan, what to do next, which runs count."""

from __future__ import annotations

import json

import pytest

from frametrace import systest, testqueue
from frametrace.testqueue import NEXT, RECORD, RESTART, RESTORE, SWITCH, Queue


def result(tweaks: dict | None, bench="Mirage Benchmark", app="cs2.exe") -> dict:
    r = {"capture": {"app": app}, "user": {"benchmark": bench}, "system": {}}
    if tweaks is not None:
        r["system"]["tweaks"] = tweaks
    return r


START = {"core_parking": "off", "mpo": "on", "fullscreen_optimizations": "on",
         "sysmain": "n/a", "dynamic_tick": "off"}  # fmt: skip


@pytest.fixture
def q(tmp_path):
    ids = ["core_parking", "mpo", "fullscreen_optimizations", "sysmain", "dynamic_tick"]
    queue = Queue.plan(ids, START, 2, " Mirage  Benchmark ")
    queue.save(tmp_path / "queue.json")
    return queue


def test_plan_switches_off_what_is_on_and_skips_what_it_cant(q):
    assert [(s.kind, s.tweak, s.target) for s in q.steps] == [
        ("baseline", None, None),
        ("tweak", "core_parking", "on"),
        ("tweak", "mpo", "off"),  # already on: measured by switching to Windows' default
        ("tweak", "dynamic_tick", "on"),
        ("again", None, None),
    ]
    assert set(q.skipped) == {"fullscreen_optimizations", "sysmain"}
    assert q.benchmark == "Mirage Benchmark" and q.ids == [
        "core_parking", "mpo", "dynamic_tick",
    ]  # fmt: skip
    assert Queue.plan(["mpo"], {"mpo": "pending"}, 2, "x").skipped == {
        "mpo": "waiting for a restart of Windows"
    }


def test_a_whole_queue(q, tmp_path):
    states = dict(START)
    assert q.todo(states) == (RECORD, None)
    fields = q.add("run1", result(states))
    assert fields == {
        "bundle": "run1", "baseline": "run1", "label": "Baseline",
        "benchmark": "Mirage Benchmark",
    }  # fmt: skip
    assert q.check(result(states, bench="mirage benchmark")) is None  # case and spaces
    q.add("run2", result(states))
    assert q.todo(states) == (NEXT, None)
    q.advance()

    # core parking: switch, record two runs, put back
    assert q.todo(states) == (SWITCH, "core_parking")
    assert q.check(result(states)) == "the tweak isn't switched yet"
    q.step.switched = True
    states["core_parking"] = "on"
    assert q.todo(states) == (RECORD, None)
    assert q.add("run3", result(states)) == {
        "bundle": "run3", "baseline": "run1", "label": "Core parking default → off",
        "benchmark": "Mirage Benchmark",
    }  # fmt: skip
    q.add("run4", result(states))
    assert q.todo(states) == (RESTORE, "core_parking")
    q.step.switched = False
    states["core_parking"] = "off"
    assert q.todo(states) == (NEXT, None)
    q.advance()

    # mpo is tested off; a run with it still on doesn't count
    q.step.switched = True
    assert q.label(q.step) == "Multiplane overlay off → on"
    assert "was off during the run; this step needs on" in q.check(result(states))
    states["mpo"] = "off"
    assert q.check(result(states)) is None
    q.add("run5", result(states))
    q.add("run6", result(states))
    q.step.switched = False
    states["mpo"] = "on"
    q.advance()

    # dynamic tick needs a restart before its runs count
    q.step.switched = True
    states["dynamic_tick"] = "pending"
    assert q.todo(states) == (RESTART, ["dynamic_tick"])
    assert "Restart Windows to finish switching Dynamic tick" in q.instruction(
        RESTART, ["dynamic_tick"], "F10"
    )
    q.save()
    resumed = Queue.load(tmp_path / "queue.json")  # Windows restarted, Frametrace opened
    states["dynamic_tick"] = "on"
    assert resumed.todo(states) == (RECORD, None)
    assert resumed.step.tweak == "dynamic_tick" and resumed.layer == "run1"


def test_runs_of_another_scene_game_or_state_dont_count(q):
    states = dict(START)
    assert "tagged Dust Benchmark" in q.check(result(states, bench="Dust Benchmark"))
    assert "couldn't read" in q.check(result(None))
    q.add("run1", result(states))
    assert "the queue's runs are cs2.exe" in q.check(result(states, app="dayz_x64.exe"))
    states["core_parking"] = "on"  # switched by hand during the baseline
    assert q.check(result(states)) == (
        "Core parking was off during the run; this step needs default"
    )
    assert q.todo(states) == ("fix", ["core_parking"])


def test_unknown_states_never_block(q):
    states = {**START, "dynamic_tick": "unknown"}  # bcdedit needs admin to read
    assert q.todo(states) == (RECORD, None)
    assert q.check(result(states)) is None


def test_counts_instruction_and_no_queue_file(q, tmp_path):
    assert q.counts() == (0, 10)  # five steps of two runs
    assert q.instruction(RECORD, None, "F10") == (
        "Record run `1` of `2` for Baseline: press `F10` in Mirage Benchmark."
    )
    q.drop()
    assert not (tmp_path / "queue.json").exists()
    assert Queue.load(tmp_path / "queue.json") is None
    (tmp_path / "queue.json").write_text("{broken")
    assert Queue.load(tmp_path / "queue.json") is None
    assert testqueue.DEFAULT_RUNS in testqueue.RUN_CHOICES


def test_a_tweak_frametrace_had_switched_goes_back_by_switching_again():
    q = Queue.plan(["mpo", "core_parking"], {"mpo": "on", "core_parking": "off"}, 2, "x",
                   applied=["mpo"])  # fmt: skip
    assert q.held == ["mpo"]
    assert q.put_back("mpo") == "on"  # Restore would drop the user's own switch too
    assert q.put_back("core_parking") == "restore"
    assert Queue.from_dict(q.to_dict()).held == ["mpo"]
    assert Queue.from_dict({k: v for k, v in q.to_dict().items() if k != "held"}).held == []
    odd = Queue.plan(["mpo"], {"mpo": "custom"}, 2, "x", applied=["mpo"])
    assert "Restore it first" in odd.skipped["mpo"] and not odd.tested


def _test(wake=60.0, work=1.0, pace=0.4):
    return {"metrics": {"wake_p99": wake, "work_p50": work, "pace_p99": pace, "sleep_mean": 1.0}}


def test_quick_mode_runs_its_own_test_and_compares(tmp_path):
    states = {"core_parking": "off", "notifications": "off"}
    q = Queue.plan(["core_parking", "notifications"], states, 2, "", mode=testqueue.QUICK)
    assert q.quick and q.todo(states) == (testqueue.TEST, None)
    assert "Leave the PC alone" in q.instruction(testqueue.TEST, None, "F10")
    q.add_test(_test(wake=60))
    q.add_test(_test(wake=62))
    assert q.todo(states) == (NEXT, None) and q.counts() == (2, 8)
    q.advance()
    q.step.switched = True
    states["core_parking"] = "on"
    assert q.todo(states) == (testqueue.TEST, None)
    q.add_test(_test(wake=40))
    q.add_test(_test(wake=41))
    assert q.todo(states) == (RESTORE, "core_parking")
    q.step.switched = False
    states["core_parking"] = "off"
    q.advance()
    q.step.switched = True
    states["notifications"] = "on"
    q.add_test(_test(wake=61))
    q.add_test(_test(wake=63))
    q.step.switched = False
    states["notifications"] = "off"
    q.advance()
    q.add_test(_test(wake=61, work=1.3))
    q.add_test(_test(wake=60, work=1.31))
    q.advance()
    assert q.todo(states) == (testqueue.DONE, None)
    (park, park_rows), (_, toast_rows) = q.results()
    assert park.tweak == "core_parking" and {r.key: r.verdict for r in park_rows}["wake_p99"] == (
        "better"
    )
    assert all(r.verdict == "same" for r in toast_rows)
    assert q.drift() == ["CPU work per frame, median"]
    text = q.results_text()
    assert "- Core parking default → off: Timer wake-up delay, 99th percentile 61 → 40" in text
    assert "- Notification toasts on → off: no clear change" in text
    assert "Drift: the last baseline differed" in text
    record = q.as_record()
    assert record["results"][0]["tweak"] == "core_parking" and record["text"] == text
    q.save(tmp_path / "queue.json")
    back = Queue.load(tmp_path / "queue.json")
    assert back.quick and back.steps[1].tests == q.steps[1].tests


def test_a_saved_bench_queue_from_before_quick_mode_still_loads(tmp_path):
    path = tmp_path / "queue.json"
    old = Queue.plan(["mpo"], {"mpo": "off"}, 2, "Mirage Benchmark").to_dict()
    del old["mode"], old["saved_to"]
    for s in old["steps"]:
        del s["tests"]
    path.write_text(json.dumps(old))
    q = Queue.load(path)
    assert q is not None and not q.quick and q.todo({"mpo": "off"}) == (RECORD, None)


def test_the_page_remembers_each_tweaks_newest_result(tmp_path):
    path = tmp_path / "results.json"
    hw = {"cpu": "AMD Ryzen 7 7800X3D", "gpu": "NVIDIA GeForce RTX 4070 Ti SUPER"}
    a = testqueue.entry(testqueue.QUICK, 5, "Core parking default → off", "better", "x", hw)
    testqueue.remember({"core_parking": a}, path)
    b = testqueue.entry(testqueue.BENCH, 3, "MPO on → off", "same", "y", hw, benchmark="Mirage")
    testqueue.remember({"mpo": b}, path)
    got = testqueue.load_results(path)
    assert set(got) == {"core_parking", "mpo"} and got["mpo"]["benchmark"] == "Mirage"
    newer = {**a, "verdict": "same"}
    testqueue.remember({"core_parking": newer}, path)
    assert testqueue.load_results(path)["core_parking"]["verdict"] == "same"
    assert testqueue.load_results(tmp_path / "missing.json") == {}
    line = testqueue.tested_line(a, hw)
    assert line.startswith("Tested ") and "quick test, `5` runs · x" in line
    assert "benchmark in Mirage, `3` runs · y" in testqueue.tested_line(b, hw)
    other = {**hw, "gpu": "NVIDIA GeForce RTX 5080"}
    assert testqueue.stale(a, other) and testqueue.tested_line(a, other).startswith(
        "Tested on another CPU or GPU"
    )
    assert not testqueue.stale(a, {})  # this PC's hardware not read yet: not stale


def test_verdict_of_rows():
    rows = systest.compare([_test(wake=60), _test(wake=61)], [_test(wake=40), _test(wake=41)])
    assert testqueue.verdict_of(rows) == "better"
    worse = systest.compare(
        [_test(work=1.0), _test(work=1.01)], [_test(work=1.3), _test(work=1.31)]
    )
    assert testqueue.verdict_of(worse) == "worse"
    mixed = systest.compare(
        [_test(wake=60, work=1.0), _test(wake=61, work=1.01)],
        [_test(wake=40, work=1.3), _test(wake=41, work=1.31)],
    )
    assert testqueue.verdict_of(mixed) == "mixed"
    assert testqueue.verdict_of([]) == "same"


def test_quick_entries_only_for_finished_steps():
    states = {"core_parking": "off", "mpo": "off"}
    q = Queue.plan(["core_parking", "mpo"], states, 2, "", mode=testqueue.QUICK)
    q.steps[0].tests = [_test(), _test()]
    q.steps[1].tests = [_test(wake=40), _test(wake=41)]  # done and put back
    q.steps[2].tests = [_test()]  # half done
    q.steps[2].switched = True
    got = q.quick_entries({"cpu": "x"})
    assert list(got) == ["core_parking"] and got["core_parking"]["verdict"] == "better"
    assert got["core_parking"]["hardware"] == {"cpu": "x", "gpu": None}


def test_a_plan_step_doesnt_ask_other_power_tweaks_for_their_start_states():
    # High performance active: the other plan reads custom and core parking reads on
    states = {"power_plan_high": "off", "power_plan_ultimate": "off", "core_parking": "off",
              "mpo": "on"}  # fmt: skip
    q = Queue.plan(list(states), states, 2, "x")
    plan_step = next(s for s in q.steps if s.tweak == "power_plan_high")
    during = {**states, "power_plan_high": "on", "power_plan_ultimate": "custom",
              "core_parking": "on"}  # fmt: skip
    assert q.mismatch(during, plan_step) == []
    assert q.mismatch({**during, "mpo": "off"}, plan_step) == ["mpo"]  # others still count
    parking = next(s for s in q.steps if s.tweak == "core_parking")
    assert q.mismatch({**states, "core_parking": "on", "power_plan_ultimate": "custom"},
                      parking) == ["power_plan_ultimate"]  # fmt: skip
