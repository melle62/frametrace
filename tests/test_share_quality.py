"""Sharing (frametrace/share.py), quality scoring (frametrace/quality.py), tools/aggregate.py."""

from __future__ import annotations

import copy
import gzip
import json
import math
import sys
from pathlib import Path

import pytest
from test_analysis_report import result_for

from frametrace import quality, share

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import aggregate

# --- helpers -----------------------------------------------------------------------------------


def scene_rows(seconds=40, scale=1.0, seed=1, spike_every=0):
    """Frames whose rate follows a fixed scene (a slow wave), like a repeatable benchmark run."""
    import random

    rnd = random.Random(seed)
    rows, t, i = [], 0.0, 0
    while t < seconds:
        base = 2.0 * (1 + 0.35 * math.sin(t / 3.0)) * scale
        f = max(0.2, rnd.gauss(base, base * 0.03))
        if spike_every and i and i % spike_every == 0:
            f = base * 8
        g = f * 0.95
        rows.append(
            {
                "app": "cs2.exe",
                "pid": 7,
                "swapchain": "0x1",
                "runtime": "DXGI",
                "present_mode": "Hardware: Independent Flip",
                "allows_tearing": 1,
                "sync_interval": 0,
                "time_s": t,
                "ms_between_presents": f,
                "ms_frame_time": f,
                "ms_cpu_busy": f * 0.5,
                "ms_cpu_wait": f * 0.05,
                "ms_gpu_busy": g,
                "ms_between_display_change": f,
            }
        )
        t += f / 1000
        i += 1
    return rows


def capture(settings=None, label="Baseline", **kw) -> dict:
    r = result_for(scene_rows(**kw))
    r["game"].update(exe="cs2.exe", name="Counter-Strike 2", name_source="steam", store_id="730")
    r["game"]["build"] = "26879581"
    r["capture"]["app"] = "cs2.exe"
    r["game_settings"] = {
        "reader": "Source 2 video config and convars",
        "source": "x",
        "settings": [list(p) for p in (settings or [("msaa_samples", "4"), ("shadows", "2")])],
    }
    r["user"] = {"label": label}
    return r


# --- what's sent ---------------------------------------------------------------------------------


def test_scrub_masks_people_not_runs():
    text = (
        r"C:\Users\Melvin\AppData\x.cfg, D:\Steam\userdata\123456789\730, mail me@example.com,"
        " id 76561198000000000, /home/melvin/.steam"
    )
    out = share.scrub_text(text)
    assert "Melvin" not in out and "melvin" not in out and "me@example.com" not in out
    assert "123456789" not in out and "76561198000000000" not in out
    assert r"C:\Users\<user>\AppData" in out and "/home/<user>/" in out
    assert share.scrub_text("RTX 4070 Ti SUPER @ 2560x1440, 280 Hz") == (
        "RTX 4070 Ti SUPER @ 2560x1440, 280 Hz"
    )


def test_capture_bundle_drops_other_apps_window_title_and_probe_errors():
    r = capture()
    r["capture"].update(foreground="cs2.exe", other_presenters=["Discord.exe", "chrome.exe"])
    r["game"]["window_title"] = "Counter-Strike 2 - Melvin's server"
    r["game"]["path"] = r"C:\Users\Melvin\Games\cs2.exe"
    r["system"]["errors"] = [r"probe failed in C:\Users\Melvin"]
    r["user"]["baseline"] = "20261126-223000-cs2"  # the run it's measured against
    r["system"]["tweaks"] = {"core_parking": "on", "mpo": "off", "game_fso": "on"}
    before = copy.deepcopy(r)
    b = share.capture_bundle(r)
    text = json.dumps(b)
    assert "Discord" not in text and "chrome" not in text and "Melvin" not in text
    assert b["capture"]["other_presenters"] == 2 and b["capture"]["foreground_is_game"] is True
    assert "window_title" not in b["game"] and b["system"]["errors"] == 1
    assert b["user"]["label"] == "Baseline"
    assert b["user"]["baseline"] == "20261126-223000-cs2"  # PRIVACY.md: what you arranged
    # PRIVACY.md: tweaks, the game's own included, never with its exe path
    assert b["system"]["tweaks"] == {"core_parking": "on", "mpo": "off", "game_fso": "on"}
    assert b["analysis"] == json.loads(json.dumps(before["analysis"]))  # numbers untouched
    assert r == before  # the saved result is untouched


def test_an_extension_run_shares_its_sections_window_and_extension():
    r = capture()
    r["capture"].update(window_s=[14.2, 104.7], extension="cs2-auto 0.1.0")
    r["sections"] = [{"id": "1", "name": "long_sightlines", "start_s": 0, "end_s": 25,
                      "frames": 9000, "avg_fps": 360.0}]  # fmt: skip
    b = share.capture_bundle(r)
    assert b["sections"] == r["sections"]  # PRIVACY.md: the measured sections
    assert b["capture"]["window_s"] == [14.2, 104.7]
    assert b["capture"]["extension"] == "cs2-auto 0.1.0"


def test_an_extension_run_shares_the_game_s_own_report():
    r = capture()
    r["game_report"] = {
        "source": "CS2 VProf", "frames": 81782, "avg_fps": 657.2, "p1_fps": 210.9,
        "span_s": [0.4, 111.2], "note": r"log in C:\Users\Melvin\cs2",
        "timings": [{"name": "FrameTotal", "avg_ms": 1.52, "p99_ms": 4.74, "frames": 81782}],
        "presentmon": {"frames": 81500, "avg_fps": 655.0, "p1_fps": 209.0, "covers_span": True},
    }  # fmt: skip
    b = share.capture_bundle(r)
    g = b["game_report"]  # PRIVACY.md: the game's own report on the run, numbers as they are
    assert g["timings"] == r["game_report"]["timings"] and g["presentmon"]["avg_fps"] == 655.0
    assert "Melvin" not in g["note"]  # strings are scrubbed like the rest


def test_start_time_is_shared_in_utc():
    r = capture()
    r["capture"]["started"] = "2026-11-26T20:00:00+01:00"
    assert share.capture_bundle(r)["capture"]["started"] == "2026-11-26T19:00:00+00:00"
    assert share.utc("not a time") is None and share.utc("2026-11-26T20:00:00") is None


def test_filtered_csv_keeps_only_the_games_rows(tmp_path):
    path = tmp_path / "presentmon.csv"
    path.write_text(
        "Application,ProcessID,MsBetweenPresents\n"
        "cs2.exe,7,2.1\nDiscord.exe,99,16.6\ncs2.exe,7,2.2\nchrome.exe,12,8.3\n",
        encoding="utf-8",
    )
    blob = share.filtered_csv(path, 7)
    text = gzip.decompress(blob).decode()
    assert text.splitlines() == [
        "Application,ProcessID,MsBetweenPresents",
        "cs2.exe,7,2.1",
        "cs2.exe,7,2.2",
    ]
    assert share.filtered_csv(path, 1234) is None
    assert share.filtered_csv(tmp_path / "missing.csv", 7) is None
    assert share.filtered_csv(path, None) is None


def test_comparison_bundle_records_goal_changes_and_advice():
    a = capture()
    b = capture(settings=[("msaa_samples", "2"), ("shadows", "2")], label="MSAA 2x", scale=0.9)
    b["user"]["advice"] = "Claude"
    out = share.comparison_bundle(a, b, "A", "B", goal="avg_fps", copied=True)
    assert out["a"] == "A" and out["b"] == "B" and out["goal"] == "avg_fps"
    assert out["settings_changed"] == [["msaa_samples", "4", "2"]]
    assert out["advice"] == "Claude" and out["copied"] is True
    assert out["status"] == "better" and out["deltas"]["Average"]["change"] > 5
    assert out["game"]["exe"] == "cs2.exe"


# --- the sharer -----------------------------------------------------------------------------------


class FakeServer:
    """Records requests; replies like the share and forget functions."""

    def __init__(self):
        self.calls, self.have_csv, self.fail, self.sent = [], set(), None, []

    def __call__(self, method, url, body, ctype):
        if self.fail:
            raise self.fail
        if method == "PUT":
            self.calls.append(("PUT", url, len(body)))
            self.have_csv.add(url)
            return 200, b""
        req = json.loads(body)
        fn = url.rsplit("/", 1)[1]
        self.calls.append((fn, req.get("kind"), req.get("id"), "csv" in req))
        self.sent.append(req)
        if fn == "forget":
            return 200, json.dumps({"ok": True, "deleted": 3}).encode()
        upload = f"https://upload/{req['id']}" if "csv" in req else None
        return 200, json.dumps({"ok": True, "changed": True, "csv_upload": upload}).encode()


def saved_capture(root: Path, name: str, result: dict) -> Path:
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "result.json").write_text(json.dumps(result), encoding="utf-8")
    (folder / "presentmon.csv").write_text(
        "Application,ProcessID,MsBetweenPresents\ncs2.exe,7,2.0\nDiscord.exe,9,16\n",
        encoding="utf-8",
    )
    return folder


def test_sync_sends_new_and_changed_things_once(tmp_path):
    server = FakeServer()
    sharer = share.Sharer(tmp_path / "shared.json", "https://inbox/fn", server)
    fa = saved_capture(tmp_path / "caps", "20261126-140400-cs2", capture())
    fb = saved_capture(tmp_path / "caps", "20261126-141000-cs2", capture(label="After"))
    caps = [(fa, json.loads((fa / "result.json").read_text())),
            (fb, json.loads((fb / "result.json").read_text()))]  # fmt: skip

    out = sharer.sync(caps)
    assert (out.sent, out.failed, out.error) == (2, 0, None)
    assert [c[0] for c in server.calls] == ["share", "PUT", "share", "PUT"]
    install = sharer.state["install"]
    assert install and json.loads((tmp_path / "shared.json").read_text())["install"] == install

    server.calls.clear()
    assert sharer.sync(caps).unchanged == 2 and server.calls == []

    caps[1][1]["user"]["label"] = "After, renamed"  # a label edit goes out again, without the CSV
    sharer.note_pair(fa, fb, "lows", None)
    out = sharer.sync(caps)
    assert out.sent == 2 and out.total == 3
    assert server.calls == [
        ("share", "capture", "20261126-141000-cs2", False),
        ("share", "comparison", "20261126-140400-cs2~20261126-141000-cs2", False),
    ]


def test_sync_stops_offline_and_resets_after_a_deleted_install(tmp_path):
    server = FakeServer()
    sharer = share.Sharer(tmp_path / "shared.json", "https://inbox/fn", server)
    fa = saved_capture(tmp_path / "caps", "20261126-140400-cs2", capture())
    caps = [(fa, json.loads((fa / "result.json").read_text()))]

    server.fail = share.ShareError("no connection")
    out = sharer.sync(caps)
    assert out.error and out.sent == 0 and sharer.state["captures"] == {}

    server.fail = share.ShareError("deleted", 410)
    sharer.install_id()
    out = sharer.sync(caps)
    assert out.error and sharer.state["install"] is None  # a new ID next time


def test_a_refused_bundle_is_skipped_not_fatal(tmp_path):
    calls = []

    def transport(method, url, body, ctype):
        req = json.loads(body) if method == "POST" else {}
        calls.append(req.get("id"))
        if req.get("id") == "bad":
            return 400, b'{"error": "bad id"}'
        return 200, b'{"ok": true, "changed": true, "csv_upload": null}'

    sharer = share.Sharer(tmp_path / "s.json", "https://inbox/fn", transport)
    good = saved_capture(tmp_path / "caps", "good", capture())
    bad = saved_capture(tmp_path / "caps", "bad", capture())
    out = sharer.sync([(bad, capture()), (good, capture())])
    assert (out.sent, out.failed, out.error) == (1, 1, None) and calls == ["bad", "good"]


def test_a_full_inbox_defers_csvs_but_not_the_data(tmp_path):
    now = [1000.0]
    puts, deferring = [], [True]

    def transport(method, url, body, ctype):
        if method == "PUT":
            puts.append(url)
            return 200, b""
        req = json.loads(body)
        if "csv" in req and deferring[0]:
            return 200, b'{"ok": true, "changed": true, "csv_upload": null, "csv_deferred": true}'
        upload = f"https://upload/{req['id']}" if "csv" in req else None
        return 200, json.dumps({"ok": True, "changed": True, "csv_upload": upload}).encode()

    sharer = share.Sharer(tmp_path / "s.json", "https://inbox/fn", transport, clock=lambda: now[0])
    caps = []
    for i in range(3):
        folder = saved_capture(tmp_path / "caps", f"20261126-14000{i}-cs2", capture())
        caps.append((folder, json.loads((folder / "result.json").read_text())))
    out = sharer.sync(caps)
    assert out.sent == 3 and puts == []  # all three bundles in, no CSV yet
    assert all(c["csv"] == "" for c in sharer.state["captures"].values())
    assert sharer.sync(caps).unchanged == 3  # inside the wait: nothing is sent again
    now[0] += share.CSV_RETRY_S + 1
    deferring[0] = False
    out = sharer.sync(caps)
    assert out.sent == 3 and len(puts) == 3
    assert all(c["csv"] not in ("", "none") for c in sharer.state["captures"].values())


def test_forget_deletes_on_the_server_and_starts_over(tmp_path):
    server = FakeServer()
    sharer = share.Sharer(tmp_path / "shared.json", "https://inbox/fn", server)
    first = sharer.install_id()
    assert sharer.forget() == 3
    assert server.calls[-1][0] == "forget"
    assert sharer.state == {
        "install": None, "captures": {}, "pairs": {}, "systests": {}, "csv_wait_until": 0,
    }  # fmt: skip
    assert sharer.install_id() != first


def test_the_contributor_id_is_made_on_the_pc_without_asking_the_server(tmp_path):
    """Shown with sharing off: the install ID is made locally and nothing is sent."""
    sharer = share.Sharer(tmp_path / "shared.json", "https://inbox/fn", lambda *a: pytest.fail())
    key = sharer.contributor
    assert len(key) == 16 and int(key, 16) >= 0
    assert key == share.public_key(sharer.state["install"])
    again = share.Sharer(tmp_path / "shared.json", "https://inbox/fn", lambda *a: pytest.fail())
    assert again.contributor == key  # saved in shared.json: the same ID next start
    sharer.reset()
    assert sharer.contributor != key  # deleting starts over as a new contributor
    assert share.contributor_url(key).endswith(f"/blob/data/contributors/{key}.md")


def test_the_inbox_files_data_under_the_key_the_window_shows():
    """The inbox's formula (WebCrypto SHA-256 in common.ts) gives this for the same ID."""
    install = "0F8E3A52-6C1D-4B7A-9E2F-3D4C5B6A7980"
    assert share.public_key(install) == "968ac1d32475696a"  # computed with Node's WebCrypto
    ts = (ROOT / "server/supabase/functions/_shared/common.ts").read_text(encoding="utf-8")
    assert f'export const KEY_PREFIX = "{share.KEY_PREFIX}";' in ts
    assert f"export const PUBLIC_KEY_LEN = {share.PUBLIC_KEY_LEN};" in ts
    assert "sha256(KEY_PREFIX + install.toLowerCase())" in ts


def test_no_endpoint_means_no_sharing(tmp_path):
    sharer = share.Sharer(tmp_path / "s.json", "", lambda *a: pytest.fail("no request"))
    assert not sharer.available
    assert sharer.sync([]).error


def test_preview_shows_what_would_be_sent(tmp_path):
    r = capture()
    r["capture"]["other_presenters"] = ["Discord.exe"]
    folder = saved_capture(tmp_path, "20261126-140400-cs2", r)
    text = share.preview(folder)
    assert "Discord" not in text and "the game's rows only" in text


# --- quality ------------------------------------------------------------------------------------


def test_capture_score_rewards_complete_clean_identified_runs():
    good = capture()
    assert quality.capture_score(good) == 100
    poor = capture(seconds=12, spike_every=40)
    poor["game_settings"] = None
    poor["user"] = {}
    failed = {c.name for c in quality.capture_checks(poor) if not c.passed}
    assert {"settings read", "long enough", "clean run", "labelled"} <= failed
    assert quality.capture_score(poor) < 50


def test_one_change_in_the_same_scene_is_usable_for_costs():
    a = capture()
    b = capture(settings=[("msaa_samples", "2"), ("shadows", "2")], scale=0.9, seed=2)
    pair = quality.judge_pair(a, b)
    assert pair.scene_r > 0.9 and pair.usable_for_costs and not pair.baseline


def test_two_identical_runs_are_an_agreeing_baseline():
    pair = quality.judge_pair(capture(), capture(seed=5))
    assert pair.baseline and pair.agreeing_baseline and not pair.usable_for_costs


def test_a_tweak_pair_is_neither_a_baseline_nor_a_settings_cost():
    a, b = capture(), capture(seed=5)
    a["system"]["tweaks"] = {"core_parking": "off", "mpo": "off"}
    b["system"]["tweaks"] = {"core_parking": "on", "mpo": "off"}
    pair = quality.judge_pair(a, b)
    assert pair.tweak_changes == [("Core parking", "default", "off")]
    assert pair.usable_for_tweaks and not pair.baseline and not pair.usable_for_costs
    c = capture(settings=[("msaa_samples", "2"), ("shadows", "2")], seed=2)
    c["system"]["tweaks"] = b["system"]["tweaks"]  # a setting and a tweak: neither counts
    both = quality.judge_pair(a, c)
    assert not both.usable_for_costs and not both.usable_for_tweaks
    d = capture(seed=7)
    d["system"]["tweaks"] = {**a["system"]["tweaks"], "game_fso": "on"}
    e = capture(seed=8)
    e["system"]["tweaks"] = {**a["system"]["tweaks"], "game_fso": "off"}
    per_game = quality.judge_pair(d, e)  # the game's own fullscreen optimizations flipped
    assert per_game.tweak_changes == [("Fullscreen optimizations (this game)", "off", "on")]
    assert per_game.usable_for_tweaks and not per_game.baseline
    old = capture(seed=6)  # captures from before tweaks were recorded judge as before
    assert quality.judge_pair(old, capture(seed=5)).baseline
    assert quality.judge_pair(a, old).baseline


def test_different_scene_system_or_several_changes_are_not_usable():
    a = capture()
    b = capture(settings=[("msaa_samples", "2"), ("shadows", "2")], seed=3)
    b["analysis"]["stats"]["second_fps"] = list(reversed(b["analysis"]["stats"]["second_fps"]))
    assert not quality.judge_pair(a, b).usable_for_costs
    c = capture(settings=[("msaa_samples", "2"), ("shadows", "2")], seed=3)
    c["system"]["cpu"] = "Another CPU"
    assert not quality.judge_pair(a, c).usable_for_costs
    d = capture(settings=[("msaa_samples", "2"), ("shadows", "0")], seed=3)
    assert not quality.judge_pair(a, d).usable_for_costs


def test_contributor_levels():
    caps = [capture(), capture(seed=5)]
    baseline = quality.judge_pair(*caps)
    assert quality.judge_contributor("x", caps, [baseline]).level == "trusted"
    assert quality.judge_contributor("x", caps, []).level == "contributing"
    assert quality.judge_contributor("x", [], []).level == "new"


# --- aggregate ------------------------------------------------------------------------------------


def write_dataset(root: Path, who: str, captures: list[tuple[str, dict]], compared=()):
    for local_id, data in captures:
        path = root / "captures" / "cs2" / who / f"{local_id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        rec = {"kind": "capture", "contributor": who, "local_id": local_id}
        rec.update(updated_at="2026-11-26T12:00:00+00:00", data=share.capture_bundle(data))
        path.write_text(json.dumps(rec), encoding="utf-8")
    for a, b in compared:
        path = root / "comparisons" / "cs2" / who / f"{a}~{b}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        rec = {"kind": "comparison", "contributor": who, "updated_at": "2026-11-27T08:00:00+00:00"}
        path.write_text(json.dumps({**rec, "data": {"a": a, "b": b}}), encoding="utf-8")


def runs(start: str, *settings_list, seed=0):
    out = []
    for i, settings in enumerate(settings_list):
        r = capture(settings=settings, seed=seed + i, scale=1.0 if settings[0][1] == "4" else 0.9)
        r["capture"]["started"] = f"2026-11-26T{start}:{i:02d}+01:00"
        out.append((f"20261126-{start.replace(':', '')}{i:02d}-cs2", r))
    return out


HIGH = [("msaa_samples", "4"), ("shadows", "2")]
LOW = [("msaa_samples", "2"), ("shadows", "2")]


def test_aggregate_counts_only_trusted_one_change_runs(tmp_path):
    # trusted: an agreeing baseline pair, then one change (found as consecutive captures)
    write_dataset(tmp_path, "aaaaaaaaaaaaaaaa", runs("14:00", HIGH, HIGH, LOW))
    # not trusted: a single one-change pair with no baseline, opened in Compare
    lone = runs("15:00", HIGH, LOW, seed=10)
    write_dataset(tmp_path, "bbbbbbbbbbbbbbbb", lone, compared=[(lone[0][0], lone[1][0])])
    ds = aggregate.load(tmp_path)
    judged, people = aggregate.judge(ds)
    assert people["aaaaaaaaaaaaaaaa"].level == "trusted"
    assert people["bbbbbbbbbbbbbbbb"].level == "contributing"
    rows = aggregate.rows_for({"cs2.exe"}, judged, people)
    assert len(rows) == 1
    row = rows[0]
    assert (row["key"], row["a"], row["b"], row["runs"], row["people"]) == (
        "msaa_samples", "4", "2", 1, 1
    )  # fmt: skip
    assert row["Average"] > 5 and row["GPU busy"] < -5
    text = aggregate.table(rows, ds.newest)
    assert "| `msaa_samples` | 4 → 2 | 1 | 1 |" in text and "As of 2026-11-27" in text
    assert "RTX 4070 Ti SUPER (2560×1440)" in text


def test_aggregate_names_the_games_resolution_on_the_display():
    on_display = capture()  # the display is 2560 × 1440; no resolution in the settings
    assert aggregate.resolution(on_display) == "2560×1440"
    stretched = capture(settings=[("defaultres", "1920"), ("defaultresheight", "1440")])
    assert aggregate.resolution(stretched) == "1920×1440 on 2560×1440"
    native = capture(settings=[("defaultres", "2560"), ("defaultresheight", "1440")])
    assert aggregate.resolution(native) == "2560×1440"
    no_display = copy.deepcopy(stretched)
    no_display["system"]["displays"] = []
    assert aggregate.resolution(no_display) == "1920×1440"
    no_display["game_settings"] = None
    assert aggregate.resolution(no_display) == "?"


def test_aggregate_writes_between_the_markers_and_checks(tmp_path, monkeypatch):
    skill = tmp_path / "skills" / "frametrace-cs2" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    original = (ROOT / "skills" / "frametrace-cs2" / "SKILL.md").read_text(encoding="utf-8")
    skill.write_text(original, encoding="utf-8")
    monkeypatch.setattr(aggregate, "SKILLS", tmp_path / "skills")
    monkeypatch.setattr(aggregate, "ROOT", tmp_path)
    data = tmp_path / "data"
    write_dataset(data, "aaaaaaaaaaaaaaaa", runs("14:00", HIGH, HIGH, LOW))
    assert aggregate.main(["--data", str(data), "--check"]) == 1
    assert aggregate.main(["--data", str(data)]) == 0
    text = skill.read_text(encoding="utf-8")
    assert "**Community data**" in text and text.count("frametrace:community-data") == 2
    assert text.replace(aggregate.BLOCK.search(text).group(0), "") == original.replace(
        aggregate.BLOCK.search(original).group(0), ""
    )  # nothing outside the markers changed
    assert aggregate.main(["--data", str(data), "--check"]) == 0


def test_an_empty_dataset_keeps_the_placeholder():
    rows = aggregate.rows_for({"cs2.exe"}, [], {})
    assert "No community data yet" in aggregate.table(rows, "")


def test_every_game_skill_and_the_template_have_the_community_markers():
    for path in [
        *ROOT.glob("skills/frametrace-*/SKILL.md"),
        ROOT / "skills/game-skill-template.md",
    ]:
        assert aggregate.BLOCK.search(path.read_text(encoding="utf-8")), path


# --- benchmark tags and bundles ---------------------------------------------------------------


def tagged(r: dict, benchmark: str | None = None, bundle: str | None = None) -> dict:
    r["user"] = {**r["user"], **({"benchmark": benchmark} if benchmark else {})}
    if bundle:
        r["user"]["bundle"] = bundle
    return r


def test_runs_of_different_benchmarks_are_not_comparable():
    a, b = tagged(capture(), "Dust Benchmark"), tagged(capture(seed=5), "Mirage Benchmark")
    pair = quality.judge_pair(a, b)
    assert not pair.passed("same benchmark") and not pair.comparable and not pair.baseline
    same = quality.judge_pair(a, tagged(capture(seed=5), "dust  benchmark"))  # case, spaces
    assert same.passed("same benchmark") and same.agreeing_baseline


def test_a_comparison_of_two_scenes_is_never_sent(tmp_path):
    server = FakeServer()
    sharer = share.Sharer(tmp_path / "shared.json", "https://inbox/fn", server)
    root = tmp_path / "caps"
    dust = saved_capture(root, "20261130-223627-cs2", tagged(capture(), "Dust Benchmark"))
    mirage = saved_capture(root, "20261201-005544-cs2", tagged(capture(seed=3), "Mirage Benchmark"))
    untagged = saved_capture(root, "20261201-010000-cs2", capture(seed=4))
    caps = [(f, json.loads((f / "result.json").read_text())) for f in (dust, mirage, untagged)]
    sharer.note_pair(dust, mirage, "avg_fps", None)
    sharer.note_pair(dust, untagged, "avg_fps", None)  # a tag on one side only: two scenes
    out = sharer.sync(caps)
    assert (out.sent, out.skipped, out.error) == (3, 2, None)  # the three captures only
    assert not [c for c in server.calls if c[:2] == ("share", "comparison")]
    # retagged to one benchmark, the pair is one scene and goes out at the next sync
    caps[1][1]["user"]["benchmark"] = "dust  benchmark"
    out = sharer.sync(caps)
    sent = [c[2] for c in server.calls if c[:2] == ("share", "comparison")]
    assert sent == ["20261130-223627-cs2~20261201-005544-cs2"] and out.skipped == 1


def test_scene_notes_name_another_game_or_benchmark():
    from frametrace import summary

    a, b = tagged(capture(), "Dust Benchmark"), tagged(capture(seed=5), "dust benchmark")
    assert summary.same_scene(a, b) and summary.scene_notes(a, b) == []
    assert summary.same_scene(capture(), capture(seed=5))  # both untagged
    c = tagged(capture(seed=6), "Mirage Benchmark")
    assert summary.scene_notes(a, c) == [
        (
            "Different benchmarks: A is Dust Benchmark, B is Mirage Benchmark."
            " Compare runs of the same scene."
        )
    ]
    d = capture(seed=7)
    d["capture"]["app"] = "DayZ_x64.exe"
    d["game"] = {"exe": "DayZ_x64.exe", "name": "DayZ"}
    notes = summary.scene_notes(capture(), d)
    assert len(notes) == 1 and notes[0].startswith("Different games:")
    assert not summary.same_scene(a, c) and not summary.same_scene(capture(), d)


def test_aggregate_pairs_runs_within_a_benchmark_only(tmp_path):
    # Dust, Mirage, Dust, Mirage in time order: consecutive runs of one benchmark pair up,
    # the runs next to each other in time (different scenes) don't
    caps = runs("14:00", HIGH, HIGH, HIGH, HIGH)
    for i, (_, r) in enumerate(caps):
        tagged(r, "Dust Benchmark" if i % 2 == 0 else "Mirage Benchmark")
    write_dataset(tmp_path, "aaaaaaaaaaaaaaaa", caps)
    judged, _ = aggregate.judge(aggregate.load(tmp_path))
    ids = [c for c, _ in caps]
    assert {(j.a, j.b) for j in judged} == {((ids[0],), (ids[2],)), ((ids[1],), (ids[3],))}
    assert {j.benchmark for j in judged} == {"Dust Benchmark", "Mirage Benchmark"}


def test_aggregate_combines_bundles_and_pairs_the_runs_inside_them(tmp_path):
    caps = runs("14:00", HIGH, HIGH, LOW, LOW)
    ids = [c for c, _ in caps]
    for i, (_, r) in enumerate(caps):
        tagged(r, "Dust Benchmark", bundle=ids[1] if i < 2 else ids[3])
    write_dataset(tmp_path, "aaaaaaaaaaaaaaaa", caps)
    ds = aggregate.load(tmp_path)
    assert aggregate.setups(ds, "aaaaaaaaaaaaaaaa", ids) == [tuple(ids[:2]), tuple(ids[2:])]
    judged, people = aggregate.judge(ds)
    sides = {(j.a, j.b): j for j in judged}
    assert set(sides) == {
        (tuple(ids[:2]), tuple(ids[2:])),  # bundle against bundle, runs combined
        ((ids[0],), (ids[1],)),  # repeats inside each bundle: baselines
        ((ids[2],), (ids[3],)),
    }
    combined = sides[(tuple(ids[:2]), tuple(ids[2:]))]
    assert combined.bundled and combined.pair.usable_for_costs
    assert people["aaaaaaaaaaaaaaaa"].agreeing_baselines == 2
    assert people["aaaaaaaaaaaaaaaa"].level == "trusted"
    assert len(aggregate.rows_for({"cs2.exe"}, judged, people)) == 1
    report = aggregate.report(judged, people)
    assert "| cs2.exe | Dust Benchmark | 3 | 1 | 3 | 2 (2) | 1 | 1 |" in report
    # the counted pair is listed with both bundles' run IDs, oldest first
    assert "## Counted pairs" in report
    counted = [ln for ln in report.splitlines() if ln.startswith("| cs2.exe | Dust Benchmark | `")]
    assert len(counted) == 1
    assert f" | {ids[0]}, {ids[1]} | {ids[2]}, {ids[3]} | " in counted[0]


def test_aggregate_pairs_each_bound_row_with_its_baseline(tmp_path):
    # a baseline, then two changes bound to it: each change pairs with the baseline as well as
    # with the row before it
    caps = runs("14:00", HIGH, LOW, [("msaa_samples", "4"), ("shadows", "0")])
    ids = [c for c, _ in caps]
    for _, r in caps:
        tagged(r, "Dust Benchmark")["user"]["baseline"] = ids[0]
    write_dataset(tmp_path, "aaaaaaaaaaaaaaaa", caps)
    ds = aggregate.load(tmp_path)
    rows = aggregate.setups(ds, "aaaaaaaaaaaaaaaa", ids)
    assert aggregate.baseline_pairs(ds, "aaaaaaaaaaaaaaaa", rows) == [
        ((ids[0],), (ids[1],)),
        ((ids[0],), (ids[2],)),
    ]
    pairs = {(a, b) for _, a, b in aggregate.candidate_pairs(ds)}
    assert ((ids[0],), (ids[2],)) in pairs  # not consecutive: only the baseline pairs them


def test_a_bundle_whose_runs_differ_counts_as_single_runs(tmp_path):
    caps = runs("14:00", HIGH, LOW)
    ids = [c for c, _ in caps]
    for _, r in caps:
        tagged(r, bundle=ids[1])
    write_dataset(tmp_path, "aaaaaaaaaaaaaaaa", caps)
    ds = aggregate.load(tmp_path)
    assert aggregate.setups(ds, "aaaaaaaaaaaaaaaa", ids) == [(ids[0],), (ids[1],)]


def test_aggregate_reads_bundled_sides_of_shared_comparisons(tmp_path):
    caps = runs("14:00", HIGH, HIGH, LOW)
    ids = [c for c, _ in caps]
    write_dataset(tmp_path, "aaaaaaaaaaaaaaaa", caps)
    path = tmp_path / "comparisons" / "cs2" / "aaaaaaaaaaaaaaaa" / "x.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"a": ids[1], "b": ids[2], "a_runs": ids[:2], "b_runs": None}
    path.write_text(json.dumps({"contributor": "aaaaaaaaaaaaaaaa", "data": data}))
    ds = aggregate.load(tmp_path)
    assert ds.comparisons == [("aaaaaaaaaaaaaaaa", tuple(ids[:2]), (ids[2],))]
    assert ("aaaaaaaaaaaaaaaa", tuple(ids[:2]), (ids[2],)) in aggregate.candidate_pairs(ds)


def test_a_compared_bundle_is_shared_as_its_runs_combined(tmp_path):
    server = FakeServer()
    sharer = share.Sharer(tmp_path / "shared.json", "https://inbox/fn", server)
    root = tmp_path / "caps"
    a1 = saved_capture(
        root, "20261127-220044-cs2", tagged(capture(), "Dust", "20261127-220240-cs2")
    )
    a2 = saved_capture(
        root, "20261127-220240-cs2", tagged(capture(seed=4), "Dust", "20261127-220240-cs2")
    )
    b = saved_capture(root, "20261127-221000-cs2", tagged(capture(settings=LOW, scale=0.9), "Dust"))
    caps = [(f, json.loads((f / "result.json").read_text())) for f in (a1, a2, b)]
    sharer.note_pair(a2, b, "avg_fps", None, a_runs=[a1, a2], a_bundle="20261127-220240-cs2")
    # a bundle compared with one of its own runs gets its own key, not "x~x"
    sharer.note_pair(a2, a2, "avg_fps", None, a_runs=[a1, a2], a_bundle="20261127-220240-cs2")
    # a run compared with itself (no bundle on either side) is never noted
    sharer.note_pair(b, b, "avg_fps", None)
    sharer.note_pair(b, b, "avg_fps", None, a_runs=[b], a_bundle="20261127-221000-cs2")
    assert len(sharer.state["pairs"]) == 2
    assert sharer.sync(caps).error is None
    keys = [c[2] for c in server.calls if c[:2] == ("share", "comparison")]
    assert keys == [
        "bundle.20261127-220240-cs2~20261127-221000-cs2",
        "bundle.20261127-220240-cs2~20261127-220240-cs2",
    ]
    data = next(r["data"] for r in server.sent if r["id"] == keys[0])
    assert data["a"] == "20261127-220240-cs2" and data["b"] == "20261127-221000-cs2"
    assert data["a_runs"] == ["20261127-220044-cs2", "20261127-220240-cs2"]
    assert data["b_runs"] is None and data["benchmark"] == {"a": "Dust", "b": "Dust"}
    # the deltas are the bundle's: its two runs averaged, as Compare showed them
    from frametrace import feed

    combined = feed.combine([(a1, caps[0][1]), (a2, caps[1][1])])
    assert data["deltas"]["Average"]["a"] == pytest.approx(
        combined["analysis"]["stats"]["avg_fps"], rel=1e-6
    )
    assert data["deltas"]["Average"]["a"] != pytest.approx(
        caps[1][1]["analysis"]["stats"]["avg_fps"]
    )


def _systest_record(tmp_path):
    from frametrace import testqueue

    states = {"core_parking": "off"}
    q = testqueue.Queue.plan(["core_parking"], states, 2, "", mode=testqueue.QUICK)
    m = {"metrics": {"wake_p99": 60.0, "work_p50": 1.0}, "samples": {"wake": 900}}
    for step in q.steps:
        step.tests = [m, m]
    record = q.as_record()
    record["system"] = {
        "cpu": "AMD Ryzen 7 7800X3D", "gpus": [{"name": "NVIDIA GeForce RTX 4070 Ti SUPER"}],
        "board": r"C:\Users\melvin\x", "tweaks": {"core_parking": "off"},
        "errors": ["probe failed for C:\\Users\\melvin"],
    }  # fmt: skip
    path = tmp_path / "20261201-141500-tweaks.json"
    path.write_text(json.dumps(record))
    return path, record


def test_a_quick_test_is_shared_as_a_systest(tmp_path):
    path, record = _systest_record(tmp_path)
    b = share.systest_bundle(record)
    # PRIVACY.md, "A system test": the PC as a capture shares it, the tests, the verdicts
    assert set(b) == {"version", "started", "runs", "seconds", "steps", "skipped", "results",
                      "drift", "system"}  # fmt: skip
    assert "text" not in b and b["started"].endswith("+00:00")  # UTC, as captures
    assert b["system"]["errors"] == 1 and "melvin" not in json.dumps(b)
    assert b["steps"][1]["tweak"] == "core_parking" and b["steps"][1]["tests"][0]["metrics"]
    assert b["results"][0]["tweak"] == "core_parking" and b["results"][0]["verdict"] == "same"
    assert share.load_systests(tmp_path) == [(path, record)]
    assert '"system"' in share.preview(path)

    sent = []

    def transport(method, url, body, ctype):
        sent.append(json.loads(body))
        return 200, b'{"ok": true}'

    sharer = share.Sharer(tmp_path / "shared.json", "https://x/fn", transport)
    out = sharer.sync([], [(path, record)])
    assert out.sent == 1 and sent[0]["kind"] == "systest"
    assert sent[0]["id"] == "20261201-141500-tweaks" and "csv" not in sent[0]
    assert sharer.total == 1 and sharer.has_shared
    assert sharer.sync([], [(path, record)]).unchanged == 1  # sent once
    assert share.CONSENT_VERSION == 2  # a new kind of data: people agree again


def _quick_test(who: str, root: Path, drift=False, n=5):
    """A finished quick test of core parking as the dataset holds it: the tweak lowers the
    timer wake-up delay's 99th percentile from about 100 µs to about 60 µs."""
    from frametrace import testqueue

    q = testqueue.Queue.plan(["core_parking"], {"core_parking": "off"}, n, "", mode=testqueue.QUICK)

    def runs(wake):
        return [
            {"metrics": {"sleep_p99": 1.5, "wake_p99": wake + i, "pace_p99": 2.0, "work_p50": 1.0}}
            for i in range(n)
        ]

    base, tweak, again = q.steps
    base.tests, tweak.tests = runs(100), runs(60)
    again.tests = runs(140 if drift else 100)
    record = q.as_record()
    record["system"] = {"cpu": "AMD Ryzen 7 7800X3D 8-Core Processor", "gpus": []}
    path = root / "systests" / "amd-ryzen-7-7800x3d" / who / "20261201-141500-tweaks.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    rec = {"kind": "systest", "contributor": who, "local_id": path.stem,
           "updated_at": "2026-12-01T13:00:00+00:00", "data": share.systest_bundle(record)}  # fmt: skip
    path.write_text(json.dumps(rec), encoding="utf-8")


def _tweak_dataset(root: Path):
    # trusted (two identical runs agree), then core parking switched with nothing else changed
    caps = runs("14:00", HIGH, HIGH, HIGH)
    for (_, r), state in zip(caps, ("off", "off", "on")):
        r["system"]["tweaks"] = {"core_parking": state, "mpo": "off"}
    write_dataset(root, "aaaaaaaaaaaaaaaa", caps)
    _quick_test("aaaaaaaaaaaaaaaa", root)
    _quick_test("bbbbbbbbbbbbbbbb", root, drift=True)


def test_aggregate_builds_the_tweak_tables(tmp_path):
    _tweak_dataset(tmp_path)
    ds = aggregate.load(tmp_path)
    assert len(ds.systests) == 2 and ds.newest.startswith("2026-12-01")
    quick, drifted = aggregate.quick_rows(ds)
    assert drifted == 1 and len(quick) == 1  # the drifting test is left out
    row = quick[0]
    assert (row["setting"], row["to"], row["tests"], row["people"]) == ("Core parking", "off", 1, 1)
    assert (row["better"], row["worse"], row["same"]) == (1, 0, 0)
    assert row["Wake-up p99"] == pytest.approx(-39.2, abs=0.1) and row["Work p50"] == 0
    assert row["cpus"] == ["Ryzen 7 7800X3D"]

    judged, people = aggregate.judge(ds)
    assert people["aaaaaaaaaaaaaaaa"].level == "trusted"
    pairs = aggregate.tweak_pair_rows(judged, people)
    assert [(r["key"], r["a"], r["b"], r["runs"], r["games"]) for r in pairs] == [
        ("Core parking", "default", "off", 1, ["cs2"])
    ]
    assert aggregate.rows_for({"cs2.exe"}, judged, people) == []  # not an in-game setting's cost

    text = aggregate.tweak_table(quick, drifted, pairs, ds.newest)
    assert "| Core parking | off | 1 | 1 | 1 | 0 | 0 | 0 | +0.0% | −39.2% |" in text
    assert "1 more left out because their baseline drifted" in text
    assert "As of 2026-12-01: 1 tweak test from 1 person on 1 CPU" in text
    assert "| Core parking | default → off | 1 | 1 |" in text and "| cs2 |" in text


def test_aggregate_writes_the_tweak_data_doc_and_checks(tmp_path, monkeypatch):
    doc = tmp_path / "docs" / "tweak-data.md"
    doc.parent.mkdir()
    original = (ROOT / "docs" / "tweak-data.md").read_text(encoding="utf-8")
    doc.write_text(original, encoding="utf-8")
    monkeypatch.setattr(aggregate, "ROOT", tmp_path)
    monkeypatch.setattr(aggregate, "game_skills", dict)
    data = tmp_path / "data"
    _tweak_dataset(data)
    assert aggregate.main(["--data", str(data), "--check"]) == 1
    assert aggregate.main(["--data", str(data)]) == 0
    text = doc.read_text(encoding="utf-8")
    assert "| Core parking | off |" in text and text.count("frametrace:tweak-data") == 2
    pattern = aggregate.TWEAK_BLOCK
    assert text.replace(pattern.search(text).group(0), "") == original.replace(
        pattern.search(original).group(0), ""
    )  # nothing outside the markers changed
    assert aggregate.main(["--data", str(data), "--check"]) == 0


def test_the_tweak_data_doc_has_the_markers_and_an_empty_dataset_reads_plainly():
    assert aggregate.TWEAK_BLOCK.search((ROOT / "docs" / "tweak-data.md").read_text("utf-8"))
    text = aggregate.tweak_table([], 2, [], "")
    assert "No quick tests shared yet (2 with a drifting baseline left out)." in text
    assert "No game benchmarks of a single tweak" in text
