"""The tweak test queue's decisions (any OS): plan, what to do next, which runs count."""

from __future__ import annotations

import json

import pytest

from frametrace import testqueue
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
