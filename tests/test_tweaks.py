"""System tweaks: switching, exact restore, state and the catalog's rules (any OS, with a fake
Windows; one round trip through the real registry on Windows, on a test key under HKCU)."""

from __future__ import annotations

import json
import sys

import pytest

from frametrace import summary, tweaks
from frametrace.tweaks import (
    BALANCED,
    DWORD,
    HIGH_PERFORMANCE,
    HKCU,
    HKLM,
    SUB_PROCESSOR,
    SZ,
    ULTIMATE,
    Boot,
    MMAgent,
    NeedsAdmin,
    PowerPlan,
    PowerSetting,
    Reg,
    RegPair,
    Service,
    Store,
    Tweak,
    TweakError,
)

CPMINCORES = "0cc5b647-c1df-4637-891a-dec35c318583"


class FakeWindows:
    """A dict-backed Windows: registry, services, power plans, boot settings, MMAgent."""

    def __init__(self) -> None:
        self.reg: dict[tuple[str, str, str], tuple[int, object]] = {}
        self.keys: set[tuple[str, str]] = set()
        self.services = {"SysMain": "auto", "WSearch": "delayed-auto", "Spooler": "auto"}
        self.plans = {BALANCED: "Balanced", HIGH_PERFORMANCE: "High performance"}
        self.active = BALANCED
        self.power: dict[tuple[str, str, str], int] = {}
        self.defaults = {(SUB_PROCESSOR, CPMINCORES): 10}
        self.boot: dict[str, str] = {}
        self.mm = {"MemoryCompression": True, "PageCombining": True}
        self.admin = True
        self.made = 0
        self.fail_after: int | None = None  # raise TweakError after this many writes

    def _write(self, hive: str) -> None:
        if hive == HKLM and not self.admin:
            raise NeedsAdmin("access denied")
        if self.fail_after is not None:
            if self.fail_after == 0:
                raise TweakError("disk on fire")
            self.fail_after -= 1

    def _k(self, hive, path, name=""):
        return (hive, path.lower(), name.lower())

    def reg_key_exists(self, hive, path):
        return (hive, path.lower()) in self.keys

    def reg_get(self, hive, path, name):
        return self.reg.get(self._k(hive, path, name))

    def reg_set(self, hive, path, name, kind, value):
        self._write(hive)
        self.keys.add((hive, path.lower()))
        self.reg[self._k(hive, path, name)] = (kind, value)

    def reg_delete(self, hive, path, name):
        self._write(hive)
        self.reg.pop(self._k(hive, path, name), None)

    def reg_delete_key_if_empty(self, hive, path):
        if not any(k[0] == hive and k[1] == path.lower() for k in self.reg):
            self.keys.discard((hive, path.lower()))

    def service_get(self, name):
        return self.services.get(name)

    def service_set(self, name, start):
        self._write(HKLM)
        self.services[name] = start

    def power_active(self):
        return self.active

    def power_set_active(self, scheme):
        self._write(HKLM)
        self.active = scheme

    def power_get(self, scheme, sub, setting):
        if (sub, setting) not in self.defaults:
            return None
        return self.power.get((scheme, sub, setting), self.defaults[(sub, setting)])

    def power_default(self, sub, setting):
        return self.defaults.get((sub, setting))

    def power_set(self, scheme, sub, setting, value):
        self._write(HKLM)
        self.power[(scheme, sub, setting)] = value

    def power_duplicate(self, template):
        self._write(HKLM)
        self.made += 1
        guid = f"00000000-0000-0000-0000-{self.made:012d}"
        self.plans[guid] = tweaks.PLAN_NAMES[template]
        return guid

    def power_delete(self, scheme):
        self.plans.pop(scheme, None)

    def power_schemes(self):
        return dict(self.plans)

    def boot_get(self, name):
        if not self.admin:
            raise NeedsAdmin("bcdedit")
        return self.boot.get(name)

    def boot_set(self, name, value):
        self._write(HKLM)
        if value is None:
            self.boot.pop(name, None)
        else:
            self.boot[name] = value

    def mmagent_get(self, feature):
        if not self.admin:
            raise NeedsAdmin("Get-MMAgent")
        return self.mm.get(feature)

    def mmagent_set(self, feature, enabled):
        self._write(HKLM)
        self.mm[feature] = enabled


@pytest.fixture
def win():
    return FakeWindows()


@pytest.fixture
def store(tmp_path):
    return Store(path=tmp_path / "tweaks.json")


def one(*changes, restart=False, off_known=True, tid="test_tweak") -> Tweak:
    return Tweak(
        tid, "Power", "Test setting", "on", "off", "does", "claim", changes,
        restart=restart, off_known=off_known,
    )  # fmt: skip


KEY = r"SOFTWARE\Frametrace\Test"

# --- the catalog -------------------------------------------------------------------------------


def test_catalog_ids_groups_and_words():
    ids = [tw.id for tw in tweaks.CATALOG]
    assert len(ids) == len(set(ids))
    assert len(ids) >= 35
    for tw in tweaks.CATALOG:
        assert tw.id.replace("_", "").isalnum() and tw.id == tw.id.lower(), tw.id
        assert tw.group in tweaks.GROUPS, tw.id
        assert tw.setting and tw.on_word and tw.off_word and tw.does and tw.claim, tw.id
        assert tw.changes, tw.id
        assert tw.mirrors in (None, "power_plan", "hags", "game_mode"), tw.id


def test_catalog_settings_belong_to_one_tweak_except_the_plans():
    seen: dict[str, str] = {}
    for tw in tweaks.CATALOG:
        for key in tw.keys:
            if key in seen:
                assert key == "power:plan", (key, seen[key], tw.id)
            seen[key] = tw.id


# Melvin's decisions (2026-12-01): no security protections, no network stack.
FORBIDDEN = (
    "deviceguard", "featuresettingsoverride", "windows defender", "kernelsehop", "tcpip",
    "afd\\parameters", "lanmanworkstation", "dnscache", "hypervisorlaunchtype", "boot:nx",
)  # fmt: skip


def test_catalog_has_no_security_or_network_changes():
    for tw in tweaks.CATALOG:
        for key in tw.keys:
            assert not any(bad in key for bad in FORBIDDEN), (tw.id, key)


def test_presets_name_real_tweaks_that_can_go_together():
    from frametrace import goals

    ids = [p.id for p in tweaks.PRESETS]
    assert len(ids) == len(set(ids))
    for p in tweaks.PRESETS:
        assert p.name and p.measured and p.tweaks, p.id
        assert p.goal is None or p.goal in goals.GOALS, p.id
        keys = [k for tid in p.tweaks for k in tweaks.get(tid).keys]
        assert len(keys) == len(set(keys)), p.id  # never both power plans


def test_preset_apply_and_restore_lists(store):
    p = tweaks.Preset("t", "Test", "lows", ("core_parking", "mpo", "sysmain"), "measured")
    states = {"core_parking": "on", "mpo": "off", "sysmain": "n/a"}
    assert tweaks.preset_state(p, states) == "partly"
    assert tweaks.preset_switch(p, states) == ["mpo"]  # on already or not on this PC: left
    assert tweaks.preset_state(p, {**states, "mpo": "on"}) == "on"
    assert tweaks.preset_state(p, {"core_parking": "off", "mpo": "custom"}) == "off"
    store.applied["mpo"] = {"saved": {}}
    assert tweaks.preset_restore(p, store) == ["mpo"]  # core parking was on before Frametrace


def test_catalog_names_read_as_changes():
    tw = tweaks.get("core_parking")
    assert tw.name == "Core parking off"
    assert tw.word("off") == "default" and tw.word("pending") == "restart pending"
    with pytest.raises(TweakError):
        tweaks.get("nope")


# --- switch and restore ----------------------------------------------------------------------


def test_switch_on_then_restore_deletes_a_value_that_was_missing(win, store):
    tw = one(Reg(HKLM, KEY, "A", 1, absent=0))
    assert tweaks.state(tw, win, store) == "off"
    tweaks.switch(tw, True, win, store)
    assert win.reg_get(HKLM, KEY, "A") == (DWORD, 1)
    assert tweaks.state(tw, win, store) == "on"
    tweaks.restore(tw, win, store)
    assert win.reg_get(HKLM, KEY, "A") is None
    assert not win.reg_key_exists(HKLM, KEY)  # the key Frametrace created is gone too
    assert tw.id not in store.applied


def test_restore_writes_back_a_custom_value_not_the_default(win, store):
    win.reg_set(HKLM, KEY, "A", DWORD, 7)
    tw = one(Reg(HKLM, KEY, "A", 1, off=0))
    assert tweaks.state(tw, win, store) == "custom"
    tweaks.switch(tw, True, win, store)
    tweaks.switch(tw, False, win, store)  # to Windows' default: the snapshot stays the first
    assert win.reg_get(HKLM, KEY, "A") == (DWORD, 0)
    tweaks.restore(tw, win, store)
    assert win.reg_get(HKLM, KEY, "A") == (DWORD, 7)
    assert win.reg_key_exists(HKLM, KEY)


def test_restore_keeps_the_value_type(win, store):
    win.reg_set(HKLM, KEY, "A", SZ, "5")
    tw = one(Reg(HKLM, KEY, "A", 1))
    tweaks.switch(tw, True, win, store)
    tweaks.restore(tw, win, store)
    assert win.reg_get(HKLM, KEY, "A") == (SZ, "5")


def test_the_store_is_written_before_windows_changes(win, store, tmp_path):
    tw = one(Reg(HKLM, KEY, "A", 1), Reg(HKLM, KEY, "B", 1))
    win.fail_after = 1  # the first write works, the second fails
    with pytest.raises(TweakError):
        tweaks.switch(tw, True, win, store)
    saved = json.loads((tmp_path / "tweaks.json").read_text())["applied"][tw.id]["saved"]
    assert set(saved) == set(tw.keys)  # restore can undo the half that happened
    win.fail_after = None
    tweaks.restore(tw, win, store)
    assert win.reg_get(HKLM, KEY, "A") is None


def test_needing_admin_before_any_change_leaves_nothing_behind(win, store):
    win.admin = False
    tw = one(Reg(HKLM, KEY, "A", 1))
    with pytest.raises(NeedsAdmin):
        tweaks.switch(tw, True, win, store)
    assert tw.id not in store.applied
    assert tw.admin and not one(Reg(HKCU, KEY, "A", 1)).admin


def test_off_is_refused_when_windows_default_is_unknown(win, store):
    tw = one(Reg(HKCU, KEY, "A", 1), off_known=False)
    with pytest.raises(TweakError, match="Restore"):
        tweaks.switch(tw, False, win, store)


def test_two_tweaks_on_one_setting_conflict(win, store):
    high, ultimate = tweaks.get("power_plan_high"), tweaks.get("power_plan_ultimate")
    tweaks.switch(high, True, win, store)
    assert win.active == HIGH_PERFORMANCE
    with pytest.raises(TweakError, match="Restore it first"):
        tweaks.switch(ultimate, True, win, store)
    tweaks.restore(high, win, store)
    assert win.active == BALANCED


def test_ultimate_plan_is_added_then_removed_on_restore(win, store):
    tw = tweaks.get("power_plan_ultimate")
    assert tweaks.state(tw, win, store) == "off"
    tweaks.switch(tw, True, win, store)
    made = store.applied[tw.id]["made"]
    assert made and win.active == made[0] and win.plans[made[0]] == "Ultimate Performance"
    assert tweaks.state(tw, win, store) == "on"
    tweaks.restore(tw, win, store)
    assert win.active == BALANCED and made[0] not in win.plans


def test_a_plan_removed_by_hand_restores_to_balanced(win, store):
    mine = "11111111-2222-3333-4444-555555555555"
    win.plans[mine] = "My plan"
    win.active = mine
    tw = tweaks.get("power_plan_high")
    tweaks.switch(tw, True, win, store)
    win.power_delete(mine)
    tweaks.restore(tw, win, store)
    assert win.active == BALANCED and not store.applied


def test_restore_all_that_fails_says_what_it_restored(win, store, monkeypatch):
    a = tweaks.get("foreground_boost")
    b = tweaks.get("notifications")
    tweaks.switch(a, True, win, store)
    tweaks.switch(b, True, win, store)
    real = tweaks.restore

    def fail_on_a(tw, *args):
        if tw.id == a.id:
            raise TweakError("no")
        return real(tw, *args)

    monkeypatch.setattr(tweaks, "restore", fail_on_a)
    out = tweaks.execute("restore", [], every=True, b=win, store=store)
    assert not out["ok"] and out["done"] == [b.id]


def test_an_installed_ultimate_plan_is_reused(win, store):
    win.plans["11111111-2222-3333-4444-555555555555"] = "Ultimate Performance"
    tw = tweaks.get("power_plan_ultimate")
    tweaks.switch(tw, True, win, store)
    assert win.active == "11111111-2222-3333-4444-555555555555"
    assert store.applied[tw.id]["made"] == []


def test_power_setting_on_default_and_restore_to_its_own_plan(win, store):
    tw = tweaks.get("core_parking")
    win.power[(BALANCED, SUB_PROCESSOR, CPMINCORES)] = 50  # the user's own value
    assert tweaks.state(tw, win, store) == "custom"
    tweaks.switch(tw, True, win, store)
    assert win.power_get(BALANCED, SUB_PROCESSOR, CPMINCORES) == 100
    tweaks.switch(tw, False, win, store)
    assert win.power_get(BALANCED, SUB_PROCESSOR, CPMINCORES) == 10  # Balanced's default
    assert tweaks.state(tw, win, store) == "off"
    win.active = HIGH_PERFORMANCE  # the user changed plans since
    tweaks.restore(tw, win, store)
    assert win.power_get(BALANCED, SUB_PROCESSOR, CPMINCORES) == 50


def test_a_power_setting_this_pc_lacks_is_not_available(win, store):
    tw = tweaks.get("pcie_aspm")
    assert tweaks.state(tw, win, store) == "n/a"
    with pytest.raises(TweakError, match="doesn't have"):
        tweaks.switch(tw, True, win, store)


def test_service_is_disabled_and_restored_to_delayed_start(win, store):
    tw = tweaks.get("search_indexer")
    assert tweaks.state(tw, win, store) == "off"
    tweaks.switch(tw, True, win, store)
    assert win.services["WSearch"] == "disabled"
    tweaks.restore(tw, win, store)
    assert win.services["WSearch"] == "delayed-auto"


def test_a_missing_service_is_not_available(win, store):
    del win.services["SysMain"]
    tw = tweaks.get("sysmain")
    assert tweaks.state(tw, win, store) == "n/a"
    with pytest.raises(TweakError, match="isn't installed"):
        tweaks.switch(tw, True, win, store)


def test_boot_setting_and_restart_pending(win, store):
    tw = tweaks.get("dynamic_tick")
    tweaks.switch(tw, True, win, store)
    assert win.boot["disabledynamictick"] == "yes"
    booted = store.changed[tw.id] - 60
    assert tweaks.state(tw, win, store, booted=booted) == "pending"
    assert tweaks.state(tw, win, store, booted=store.changed[tw.id] + 60) == "on"
    tweaks.restore(tw, win, store)
    assert "disabledynamictick" not in win.boot


def test_unreadable_without_admin_is_unknown_unless_frametrace_switched_it(win, store):
    tw = tweaks.get("memory_compression")
    tweaks.switch(tw, True, win, store)
    assert win.mm["MemoryCompression"] is False
    win.admin = False
    late = store.changed[tw.id] + 60
    assert tweaks.state(tw, win, store, booted=late) == "on"  # Frametrace's own record
    assert tweaks.state(tw, win, Store(), booted=late) == "unknown"


def test_hags_without_its_registry_value_is_unknown(win, store):
    assert tweaks.state(tweaks.get("hags"), win, store) == "unknown"


def test_reg_pair_keeps_the_other_pairs(win, store):
    tw = tweaks.get("windowed_optimizations")
    c = tw.changes[0]
    win.reg_set(HKCU, c.path, c.name, SZ, "VRROptimizeEnable=0;")
    assert tweaks.state(tw, win, store) == "off"
    tweaks.switch(tw, True, win, store)
    assert win.reg_get(HKCU, c.path, c.name)[1] == "VRROptimizeEnable=0;SwapEffectUpgradeEnable=1;"
    assert tweaks.state(tw, win, store) == "on"
    tweaks.switch(tw, False, win, store)
    assert win.reg_get(HKCU, c.path, c.name)[1] == "VRROptimizeEnable=0;"
    tweaks.restore(tw, win, store)
    assert win.reg_get(HKCU, c.path, c.name) == (SZ, "VRROptimizeEnable=0;")


def test_pairs_and_with_pair():
    assert tweaks.pairs("a=1; b=0;;junk;") == {"a": "1", "b": "0"}
    assert tweaks.with_pair("", "x", "1") == "x=1;"
    assert tweaks.with_pair("a=1;x=0;", "x", "1") == "a=1;x=1;"
    assert tweaks.with_pair("a=1;x=0;", "x", None) == "a=1;"


def test_restore_all_newest_first_and_reconcile(win, store):
    a = tweaks.get("foreground_boost")
    b = tweaks.get("notifications")
    tweaks.switch(a, True, win, store)
    tweaks.switch(b, True, win, store)
    assert tweaks.restore_all(win, store)[0] == b.id
    assert not store.applied
    # a tweak restored behind Frametrace's back (the restore script) is forgotten
    tweaks.switch(a, True, win, store)
    c = a.changes[0]
    win.reg_delete(c.hive, c.path, c.name)
    assert tweaks.reconcile(win, store) == [a.id]
    assert not store.applied


# --- the restore script ------------------------------------------------------------------------


def test_a_power_setting_is_not_switched_again_on_another_plan(win, store):
    tw = tweaks.get("core_parking")
    tweaks.switch(tw, True, win, store)  # saved for Balanced
    tweaks.switch(tweaks.get("power_plan_high"), True, win, store)
    with pytest.raises(TweakError, match="power plan changed"):
        tweaks.switch(tw, True, win, store)  # would change High performance, which no one saved
    assert win.power_get(HIGH_PERFORMANCE, SUB_PROCESSOR, CPMINCORES) == 10
    tweaks.restore_all(win, store)
    assert win.active == BALANCED and not store.applied
    assert win.power_get(BALANCED, SUB_PROCESSOR, CPMINCORES) == 10


def test_an_added_plan_stays_while_a_setting_saved_on_it_is_applied(win, store):
    plan, parking = tweaks.get("power_plan_ultimate"), tweaks.get("core_parking")
    tweaks.switch(plan, True, win, store)
    made = store.applied[plan.id]["made"][0]
    tweaks.switch(parking, True, win, store)  # saved for the plan Frametrace added
    with pytest.raises(TweakError, match="Restore that first"):
        tweaks.restore(plan, win, store)
    assert made in win.plans and plan.id in store.applied
    tweaks.restore(parking, win, store)
    tweaks.restore(plan, win, store)
    assert made not in win.plans and win.active == BALANCED and not store.applied


def test_a_power_setting_on_a_plan_that_is_gone_restores_as_nothing(win, store):
    tw = tweaks.get("core_parking")
    win.plans["11111111-2222-3333-4444-555555555555"] = "Mine"
    win.active = "11111111-2222-3333-4444-555555555555"
    tweaks.switch(tw, True, win, store)
    win.active = BALANCED
    del win.plans["11111111-2222-3333-4444-555555555555"]  # the user deleted the plan
    tweaks.restore(tw, win, store)
    assert not store.applied
    assert ("11111111-2222-3333-4444-555555555555", SUB_PROCESSOR, CPMINCORES) in win.power


def test_restore_script_doubles_percent_signs():
    assert tweaks._q('a%PATH%"b') == '"a%%PATH%%""b"'


def test_restore_script_has_every_kind_and_goes_away(win, store, tmp_path):
    win.reg_set(HKLM, tweaks.KERNEL, "GlobalTimerResolutionRequests", DWORD, 0)
    for tid in (
        "timer_global", "notifications", "sysmain", "core_parking", "power_plan_ultimate",
        "dynamic_tick", "memory_compression",
    ):  # fmt: skip
        tweaks.switch(tweaks.get(tid), True, win, store)
    raw = (tmp_path / tweaks.SCRIPT_NAME).read_bytes()
    script = raw.decode("utf-8")
    assert 'reg add "HKLM\\' in script and "GlobalTimerResolutionRequests" in script
    assert 'reg delete "HKCU\\' in script and "ToastEnabled" in script
    assert "sc config SysMain start= auto" in script
    assert f"powercfg /setacvalueindex {BALANCED} {SUB_PROCESSOR} {CPMINCORES} 10" in script
    assert f"powercfg /setactive {BALANCED}" in script and "powercfg /delete " in script
    assert "bcdedit /deletevalue {current} disabledynamictick" in script
    assert "Enable-MMAgent -MemoryCompression" in script
    assert b"\r\n" in raw and b"\r\r" not in raw
    tweaks.restore_all(win, store)
    assert not (tmp_path / tweaks.SCRIPT_NAME).exists()


# --- captures ----------------------------------------------------------------------------------


def test_states_cover_the_catalog(win, store):
    got = tweaks.states(win, store)
    assert set(got) == set(tweaks.BY_ID)
    assert got["game_mode"] == "on"  # missing value: Windows' default is on
    assert got["notifications"] == "off"


def test_changes_between_captures():
    a = {"core_parking": "off", "hags": "on", "timer_global": "unknown", "gone_tweak": "on"}
    b = {"core_parking": "on", "hags": "off", "timer_global": "on", "gone_tweak": "off"}
    assert tweaks.changes(a, b) == [
        ("Core parking", "default", "off"),  # hags: sysinfo's own HAGS line says it
        ("gone_tweak", "on", "off"),  # a tweak a later Frametrace dropped keeps its id
    ]
    assert tweaks.active({"core_parking": "on", "mpo": "pending", "hags": "on"}) == [
        ("Core parking", "off"),
        ("Multiplane overlay", "restart pending"),
    ]


def test_report_and_system_tab_list_the_tweaks_that_are_on():
    from frametrace import report

    sysd = {"cpu": "AMD Ryzen 7 7800X3D", "tweaks": {"foreground_boost": "on", "mpo": "off"}}
    lines = report.render_system(sysd)
    assert lines[-1] == "Tweaks: Foreground boost: short, 3×"
    sections = dict(summary.system_sections(lines))
    assert ("Foreground boost", "short, 3×") in sections["Windows settings"]
    assert all(k != "Tweaks" for k, _ in sections["Hardware"])
    assert not any(line.startswith("Tweaks") for line in report.render_system({"cpu": "x"}))


def test_system_changes_name_a_tweak_and_ignore_older_captures():
    old = {"system": {"power_plan": "Balanced"}}
    a = {"system": {"power_plan": "Balanced", "tweaks": {"mpo": "off"}}}
    b = {"system": {"power_plan": "Balanced", "tweaks": {"mpo": "on"}}}
    assert summary.system_changes(a, b) == [("Multiplane overlay", "on", "off")]
    assert summary.system_changes(old, b) == []


# --- the real registry (Windows) ---------------------------------------------------------------


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_real_registry_round_trip_on_a_test_key(store):
    b = tweaks.WindowsBackend()
    path = r"Software\Frametrace-test\tweaks"
    tw = one(Reg(HKCU, path, "Value", 1, absent=0), RegPair(HKCU, path, "Pairs", "x", "1"))
    try:
        tweaks.switch(tw, True, b, store)
        assert b.reg_get(HKCU, path, "Value")[1] == 1
        assert b.reg_get(HKCU, path, "Pairs")[1] == "x=1;"
        assert tweaks.state(tw, b, store) == "on"
        tweaks.restore(tw, b, store)
        assert b.reg_get(HKCU, path, "Value") is None
        assert not b.reg_key_exists(HKCU, path)
    finally:
        b.reg_delete(HKCU, path, "Value")
        b.reg_delete(HKCU, path, "Pairs")
        b.reg_delete_key_if_empty(HKCU, path)
        b.reg_delete_key_if_empty(HKCU, r"Software\Frametrace-test")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_real_power_plans_read():
    b = tweaks.WindowsBackend()
    active = b.power_active()
    assert len(active) == 36
    assert active in b.power_schemes()
    # every power setting reads as a number or as missing; nothing is written
    for tw in tweaks.CATALOG:
        for c in tw.changes:
            if isinstance(c, PowerSetting):
                v = b.power_get(active, c.subgroup, c.setting)
                assert v is None or isinstance(v, int)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_real_probe_reads_every_tweak():
    got = tweaks.probe()
    assert set(got) == set(tweaks.BY_ID)
    assert set(got.values()) <= {"on", "off", "custom", "unknown", "pending", "n/a"}


def test_boot_and_mmagent_and_plan_changes_say_they_need_admin():
    assert Boot("x", "y").admin and MMAgent("PageCombining").admin
    assert PowerPlan(ULTIMATE).admin and Service("x", "a", "b").admin
    assert PowerSetting("a", "b", 1).admin
