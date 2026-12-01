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
        self.subkeys: dict[tuple[str, str], list[str]] = {}
        self.running: dict[str, bool] = {}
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

    def reg_subkeys(self, hive, path):
        return self.subkeys.get((hive, path.lower()))

    def service_running(self, name):
        return self.running.get(name)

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
    # 39 before the safety review, 20 after it, then VRR for older games and the forced
    # platform clock fix (docs/project/system-tweaks.md)
    assert len(ids) == 22
    assert not set(ids) & tweaks.RETIRED_IDS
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
    p = tweaks.Preset("t", "Test", "lows", ("core_parking", "game_capture", "sysmain"), "m")
    states = {"core_parking": "on", "game_capture": "off", "sysmain": "n/a"}
    assert tweaks.preset_state(p, states) == "partly"
    # on already or not on this PC: left
    assert tweaks.preset_switch(p, states, DESKTOP) == ["game_capture"]
    assert tweaks.preset_state(p, {**states, "game_capture": "on"}) == "on"
    assert tweaks.preset_state(p, {"core_parking": "off", "game_capture": "custom"}) == "off"
    store.applied["game_capture"] = {"saved": {}}
    # core parking was on before Frametrace
    assert tweaks.preset_restore(p, store) == ["game_capture"]


# the dev PC: one-CCD X3D desktop, 32 GB, NVMe, Windows 11 26H2
DESKTOP = tweaks.Machine(
    x3d_dual=False, hybrid=False, laptop=False, ram_gb=32, ssd=True, build=28000
)


def test_every_preset_tweak_may_be_in_a_preset():
    for p in tweaks.PRESETS:
        for tid in p.tweaks:
            tw = tweaks.get(tid)
            assert tw.preset and tid not in tweaks.RETIRED_IDS, (p.id, tid)


def test_gates_name_real_rules_and_fixes_stay_out_of_presets():
    for tw in tweaks.CATALOG:
        assert set(tw.avoid) <= set(tweaks.GATES), tw.id
    fixes = {tw.id for tw in tweaks.CATALOG if not tw.preset}
    assert fixes == {"mpo", "dynamic_tick", "search_indexer", "print_spooler", "platform_clock"}


@pytest.mark.parametrize(
    "machine, gated",
    [
        (DESKTOP, set()),
        (
            tweaks.Machine(x3d_dual=True, hybrid=False, laptop=False, ram_gb=64, ssd=True,
                           build=26100),
            {"power_plan_high", "core_parking", "min_processor_state"},
        ),
        (
            tweaks.Machine(x3d_dual=False, hybrid=True, laptop=True, ram_gb=16, ssd=True,
                           build=19045),
            {"power_plan_high", "core_parking", "min_processor_state", "pcie_aspm",
             "dynamic_tick", "timer_global", "windowed_optimizations", "memory_compression"},
        ),
        (
            tweaks.Machine(x3d_dual=False, hybrid=False, laptop=False, ram_gb=8, ssd=False,
                           build=22631),
            {"memory_compression", "page_combining", "sysmain"},
        ),
    ],
)  # fmt: skip
def test_hardware_gates(machine, gated):
    got = {tw.id for tw in tweaks.CATALOG if tweaks.gate(tw, machine)}
    assert got == gated


def test_a_preset_never_switches_a_gated_or_unknown_tweak():
    ids = tuple(tw.id for tw in tweaks.CATALOG)
    p = tweaks.Preset("all", "All", None, ids, "m")
    off = dict.fromkeys(ids, "off")
    for m in (
        DESKTOP, tweaks.Machine(),
        tweaks.Machine(x3d_dual=True, hybrid=True, laptop=True, ram_gb=8, ssd=False, build=1),
    ):  # fmt: skip
        got = tweaks.preset_switch(p, off, m)
        for tid in got:
            tw = tweaks.get(tid)
            assert tw.preset and not tweaks.gate(tw, m) and not tweaks.gate_unknown(tw, m)
    assert "core_parking" in tweaks.preset_switch(p, off, DESKTOP)
    assert "core_parking" not in tweaks.preset_switch(p, off, tweaks.Machine())  # unknown
    assert "mpo" not in tweaks.preset_switch(p, off, DESKTOP)  # a fix, never a preset's


def test_a_gated_tweak_is_refused_and_a_retired_one_only_restores(win, store):
    x3d = tweaks.Machine(x3d_dual=True)
    out = tweaks.execute("on", ["core_parking"], b=win, store=store, m=x3d)
    assert not out["ok"] and "not for this PC" in out["error"] and not store.applied
    assert tweaks.execute("on", ["core_parking"], b=win, store=store, m=DESKTOP)["ok"]
    old = tweaks.get("foreground_boost")  # retired: older stores and captures still name it
    assert old not in tweaks.CATALOG
    with pytest.raises(TweakError, match="taken out"):
        tweaks.switch(old, True, win, store)
    store.applied[old.id] = {"at": 1, "saved": {old.keys[0]: old.changes[0].snapshot(win)}}
    win.reg_set(HKLM, old.changes[0].path, old.changes[0].name, DWORD, 0x26)
    tweaks.restore_all(win, store)
    assert win.reg_get(HKLM, old.changes[0].path, old.changes[0].name) is None


def test_system_responsiveness_never_goes_below_ten():
    c = tweaks.get("system_responsiveness").changes[0]
    assert c.on == 10 and c.off == 20  # below 10 Windows counts 20 (Microsoft's MMCSS page)


def test_parse_topology_tells_two_ccd_x3d_and_hybrid():
    import struct

    def core(eff):
        return struct.pack("<IIBB", 0, 48, 0, eff) + bytes(38)

    def l3(mb):
        return struct.pack("<IIBBHI", 2, 48, 3, 16, 64, mb * 2**20) + bytes(32)

    assert tweaks.parse_topology(core(0) * 2 + l3(96) + l3(32)) == (True, False)
    assert tweaks.parse_topology(core(0) * 2 + l3(96)) == (False, False)  # 7800X3D
    assert tweaks.parse_topology(core(1) + core(0) + l3(36)) == (False, True)  # Intel hybrid
    assert tweaks.parse_topology(b"") == (None, None)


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
    high, ultimate = tweaks.get("power_plan_high"), one(PowerPlan(ULTIMATE), tid="ultimate")
    tweaks.switch(high, True, win, store)
    assert win.active == HIGH_PERFORMANCE
    with pytest.raises(TweakError, match="Restore it first"):
        tweaks.switch(ultimate, True, win, store)
    tweaks.restore(high, win, store)
    assert win.active == BALANCED


def test_a_hidden_plan_is_added_then_removed_on_restore(win, store):
    del win.plans[HIGH_PERFORMANCE]  # Windows hides High performance on some PCs
    tw = tweaks.get("power_plan_high")
    assert tweaks.state(tw, win, store) == "off"
    tweaks.switch(tw, True, win, store)
    made = store.applied[tw.id]["made"]
    assert made and win.active == made[0] and win.plans[made[0]] == "High performance"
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
    a = tweaks.get("system_responsiveness")
    b = tweaks.get("game_capture")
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


def test_an_installed_copy_of_a_plan_is_reused(win, store):
    del win.plans[HIGH_PERFORMANCE]
    win.plans["11111111-2222-3333-4444-555555555555"] = "High performance"
    tw = tweaks.get("power_plan_high")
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
    a = tweaks.get("system_responsiveness")
    b = tweaks.get("game_capture")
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
    del win.plans[HIGH_PERFORMANCE]
    plan, parking = tweaks.get("power_plan_high"), tweaks.get("core_parking")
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
    del win.plans[HIGH_PERFORMANCE]  # so Frametrace adds it, and the script removes it
    for tid in (
        "timer_global", "game_capture", "sysmain", "core_parking", "power_plan_high",
        "dynamic_tick", "memory_compression",
    ):  # fmt: skip
        tweaks.switch(tweaks.get(tid), True, win, store)
    raw = (tmp_path / tweaks.SCRIPT_NAME).read_bytes()
    script = raw.decode("utf-8")
    assert 'reg add "HKLM\\' in script and "GlobalTimerResolutionRequests" in script
    assert 'reg delete "HKCU\\' in script and "AppCaptureEnabled" in script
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
    assert set(got) == {tw.id for tw in tweaks.CATALOG}  # retired tweaks aren't recorded
    assert got["game_mode"] == "on"  # missing value: Windows' default is on
    assert got["background_apps"] == "off"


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

    sysd = {"cpu": "AMD Ryzen 7 7800X3D", "tweaks": {"system_responsiveness": "on", "mpo": "off"}}
    lines = report.render_system(sysd)
    assert lines[-1] == "Tweaks: MMCSS reserve: 10%"
    sections = dict(summary.system_sections(lines))
    assert ("MMCSS reserve", "10%") in sections["Windows settings"]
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
    assert set(got) == {tw.id for tw in tweaks.CATALOG}
    assert set(got.values()) <= {"on", "off", "custom", "unknown", "pending", "n/a"}


@pytest.mark.real_machine
@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_real_detect_reads_this_pc_without_failing():
    m = tweaks.detect()  # read-only: CPU topology, battery, RAM, system drive, build
    assert m.build and m.build >= 19041
    assert m.ram_gb is None or m.ram_gb > 1
    assert all(v is None or isinstance(v, bool) for v in (m.x3d_dual, m.hybrid, m.laptop, m.ssd))


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_real_x3d_probes_read_services_packages_and_the_plan():
    b = tweaks.WindowsBackend()  # read-only: a service's status, HKCU's subkeys, the plan
    assert b.service_running("EventLog") is True
    assert b.service_running("frametrace-no-such-service") is None
    assert "Microsoft" in (b.reg_subkeys(HKCU, "Software") or [])
    checks = tweaks.probe_x3d()
    assert len(checks) == 4 and all(isinstance(words, str) and words for _, words in checks)


def test_boot_and_mmagent_and_plan_changes_say_they_need_admin():
    assert Boot("x", "y").admin and MMAgent("PageCombining").admin
    assert PowerPlan(ULTIMATE).admin and Service("x", "a", "b").admin
    assert PowerSetting("a", "b", 1).admin


# --- a standard user who approves UAC with an administrator's password -------------------------


def test_hkcu_tweaks_never_mix_with_changes_that_need_an_administrator():
    for tw in (*tweaks.CATALOG, *tweaks.RETIRED):
        assert len({c.admin for c in tw.changes}) == 1, tw.id


def test_hkcu_tweaks_run_in_this_process_and_the_helper_gets_this_users_store(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(tweaks.sys, "platform", "win32")
    monkeypatch.setattr(tweaks, "is_admin", lambda: False)
    monkeypatch.setattr(tweaks, "STORE_PATH", tmp_path / "tweaks.json")
    calls = []

    def execute(action, ids, every=False, *a, **k):
        calls.append(("here", action, ids, every))
        return {"ok": True, "error": "", "done": list(ids)}

    def elevated(args, timeout=120):
        calls.append(("helper", args))
        return {"ok": True, "error": "", "done": args[1:]}

    monkeypatch.setattr(tweaks, "execute", execute)
    monkeypatch.setattr(tweaks, "run_elevated", elevated)
    out = tweaks.run("on", ["game_capture", "core_parking", "background_apps"])
    assert calls == [
        ("here", "on", ["game_capture", "background_apps"], False),
        ("helper", ["on", "core_parking"]),
    ]
    assert out["ok"] and out["done"] == ["game_capture", "background_apps", "core_parking"]
    # Restore all: HKCU here, the rest through the helper, each newest first
    store = Store(path=tmp_path / "tweaks.json")
    store.applied = {"game_capture": {"at": 1}, "core_parking": {"at": 2}, "sysmain": {"at": 3}}
    store.save()
    calls.clear()
    tweaks.run("restore", [], every=True)
    assert calls == [
        ("here", "restore", ["game_capture"], False),
        ("helper", ["restore", "sysmain", "core_parking"]),
    ]


def test_the_helper_reads_and_writes_the_store_it_is_given(tmp_path, monkeypatch):
    win = FakeWindows()
    monkeypatch.setattr(tweaks, "backend", lambda: win)
    monkeypatch.setattr(tweaks, "detect", lambda: DESKTOP)
    mine = tmp_path / "user" / "tweaks.json"
    result = tmp_path / "result.json"
    rc = tweaks.cli(["on", "core_parking", "--store", str(mine), "--result", str(result)])
    assert rc == 0 and json.loads(result.read_text())["done"] == ["core_parking"]
    assert "core_parking" in Store.load(mine).applied
    assert (mine.parent / tweaks.SCRIPT_NAME).exists()  # the restore script sits beside it


# --- pairs and flags that share one value ------------------------------------------------------

DX = r"Software\Microsoft\DirectX\UserGpuPreferences"


def test_two_pairs_of_one_value_restore_exactly_in_either_order(win, store):
    windowed, vrr = tweaks.get("windowed_optimizations"), tweaks.get("vrr_optimize")
    for first, second in ((windowed, vrr), (vrr, windowed)):
        win.reg.clear()
        win.keys.clear()
        tweaks.switch(windowed, True, win, store)
        tweaks.switch(vrr, True, win, store)
        got = win.reg_get(HKCU, DX, "DirectXUserGlobalSettings")[1]
        assert tweaks.pairs(got) == {"SwapEffectUpgradeEnable": "1", "VRROptimizeEnable": "1"}
        tweaks.restore(first, win, store)
        left = win.reg_get(HKCU, DX, "DirectXUserGlobalSettings")[1]
        assert tweaks.pairs(left) == {second.changes[0].pair: "1"}  # the other one stays
        assert tweaks.state(second, win, store) == "on"
        tweaks.restore(second, win, store)
        # nothing was there: the value is gone again (restored newest first, the key too)
        assert win.reg_get(HKCU, DX, "DirectXUserGlobalSettings") is None
        assert win.reg_key_exists(HKCU, DX) == (first is windowed)  # an empty key at most


def test_a_pair_restores_the_string_exactly_when_nothing_else_changed(win, store):
    win.reg_set(HKCU, DX, "DirectXUserGlobalSettings", SZ, "AutoHDREnable=1; VRROptimizeEnable=0;")
    vrr = tweaks.get("vrr_optimize")
    tweaks.switch(vrr, True, win, store)
    assert tweaks.state(vrr, win, store) == "on"
    tweaks.restore(vrr, win, store)
    assert win.reg_get(HKCU, DX, "DirectXUserGlobalSettings") == (
        SZ,
        "AutoHDREnable=1; VRROptimizeEnable=0;",
    )  # as written, spaces and all


LAYERS = tweaks.LAYERS
GAME = r"C:\Games\Counter-Strike Global Offensive\game\bin\win64\cs2.exe"


def test_a_compatibility_flag_joins_and_leaves_the_users_own(win, store):
    fso = tweaks.find(f"game_fso@{GAME}")
    assert fso is not None and fso.group == tweaks.GAME_GROUP and not fso.admin
    assert tweaks.state(fso, win, store) == "off"  # Windows' default: optimizations on
    win.reg_set(HKCU, LAYERS, GAME, SZ, "~ RUNASADMIN")
    tweaks.switch(fso, True, win, store)
    assert win.reg_get(HKCU, LAYERS, GAME)[1] == "~ RUNASADMIN DISABLEDXMAXIMIZEDWINDOWEDMODE"
    assert tweaks.state(fso, win, store) == "on"
    tweaks.restore(fso, win, store)
    assert win.reg_get(HKCU, LAYERS, GAME) == (SZ, "~ RUNASADMIN")
    # no value before: none after; and the user's later flags survive a restore
    win.reg.clear()
    tweaks.switch(fso, True, win, store)
    assert win.reg_get(HKCU, LAYERS, GAME)[1] == "~ DISABLEDXMAXIMIZEDWINDOWEDMODE"
    win.reg_set(HKCU, LAYERS, GAME, SZ, "~ DISABLEDXMAXIMIZEDWINDOWEDMODE HIGHDPIAWARE")
    tweaks.restore(fso, win, store)
    assert win.reg_get(HKCU, LAYERS, GAME)[1] == "~ HIGHDPIAWARE"
    assert tweaks.tokens("$ ~ a  b") == ["A", "B"]


def test_per_game_tweaks_bind_to_an_exe_and_restore_without_the_captures(win, store):
    gpu = tweaks.get(f"game_gpu@{GAME}")
    assert gpu.name == "GPU preference high performance" and not gpu.preset
    assert tweaks.get("game_gpu@C:\\x.exe").changes[0].name == "C:\\x.exe"
    with pytest.raises(TweakError):
        tweaks.get("game_nope@C:\\x.exe")
    out = tweaks.execute("on", [f"game_gpu@{GAME}", f"game_fso@{GAME}"], b=win, store=store,
                         m=tweaks.Machine(gpus=2))  # fmt: skip
    assert out["ok"], out
    assert win.reg_get(HKCU, DX, GAME)[1] == "GpuPreference=2;"
    states = tweaks.probe_games([GAME], win, store)
    assert states == {f"game_fso@{GAME}": "on", f"game_gpu@{GAME}": "on"}
    assert tweaks.game_states(GAME, win) == {"game_fso": "on", "game_gpu": "on"}
    script = (store.path.with_name(tweaks.SCRIPT_NAME)).read_bytes().decode()
    assert f"rem GPU preference high performance for {GAME}" in script
    assert tweaks.split_admin("on", [f"game_fso@{GAME}"], False, store) == (
        [f"game_fso@{GAME}"],
        [],
    )
    tweaks.restore_all(win, store)
    assert store.applied == {} and win.reg_get(HKCU, DX, GAME) is None
    # one GPU: nothing to prefer
    out = tweaks.execute("on", [f"game_gpu@{GAME}"], b=win, store=store, m=tweaks.Machine(gpus=1))
    assert not out["ok"] and "not for this PC" in out["error"]


def test_a_captures_per_game_states_name_its_runs():
    a = {"core_parking": "off", "game_fso": "off"}
    b = {"core_parking": "off", "game_fso": "on"}
    assert tweaks.changes(a, b) == [("Fullscreen optimizations (this game)", "on", "off")]
    assert ("Fullscreen optimizations (this game)", "off") in tweaks.active(b)


def test_the_forced_platform_clock_fix_removes_and_restores_exactly(win, store, monkeypatch):
    monkeypatch.setattr(tweaks, "boot_time", lambda: 0.0)  # a boot setting: not "pending" here
    fix = tweaks.get("platform_clock")
    assert tweaks.state(fix, win, store) == "on"  # nothing forced: nothing to do
    win.boot["useplatformclock"] = "Yes"
    assert tweaks.state(fix, win, store) == "custom"  # one of the two forced
    win.boot["useplatformtick"] = "Yes"
    assert tweaks.state(fix, win, store) == "off"
    tweaks.switch(fix, True, win, store)
    assert win.boot == {} and tweaks.state(fix, win, store) == "on"
    with pytest.raises(TweakError):  # Frametrace never forces it
        tweaks.switch(fix, False, win, Store(path=store.path.with_name("other.json")))
    tweaks.restore(fix, win, store)
    assert win.boot == {"useplatformclock": "Yes", "useplatformtick": "Yes"}
    lines = tweaks.restore_lines(fix, {"saved": {"boot:useplatformclock": {"value": "Yes"}}})
    assert lines == ["bcdedit /set {current} useplatformclock Yes"]


def test_the_x3d_check_says_what_amds_driver_needs(win):
    win.subkeys[(HKCU, tweaks.PACKAGES.lower())] = ["Microsoft.XboxGamingOverlay_7.0_x64__8w"]
    win.running[tweaks.X3D_SERVICE] = True
    got = tweaks.x3d_check(win)
    assert [ok for ok, _ in got] == [True, True, True, True]
    win.active = HIGH_PERFORMANCE
    win.reg_set(HKCU, r"Software\Microsoft\GameBar", "AutoGameModeEnabled", DWORD, 0)
    win.subkeys[(HKCU, tweaks.PACKAGES.lower())] = []
    win.running.clear()
    got = tweaks.x3d_check(win)
    assert [ok for ok, _ in got] == [False, False, False, False]
    assert "High performance" in got[0][1] and "chipset driver" in got[3][1]
    win.running[tweaks.X3D_SERVICE] = False
    assert "stopped" in tweaks.x3d_check(win)[3][1]
    del win.subkeys[(HKCU, tweaks.PACKAGES.lower())]
    assert tweaks.x3d_check(win)[2][0] is None  # couldn't tell


def test_a_reconcile_sees_a_pair_put_back_by_hand(win, store):
    vrr = tweaks.get("vrr_optimize")
    tweaks.switch(vrr, True, win, store)
    win.reg_set(HKCU, DX, "DirectXUserGlobalSettings", SZ, "SwapEffectUpgradeEnable=1;")
    assert tweaks.reconcile(win, store) == ["vrr_optimize"]  # its pair is gone again


def test_registry_reads_finds_value_names_in_system_files(tmp_path, monkeypatch):
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
    import registry_reads

    sys32 = tmp_path / "System32"
    (sys32 / "drivers").mkdir(parents=True)
    (sys32 / "drivers" / "dxgkrnl.sys").write_bytes(b"\0" + "HwSchMode".encode("utf-16-le"))
    (sys32 / "ntoskrnl.exe").write_bytes(b"GlobalTimerResolutionRequests\0")
    (sys32 / "dwmcore.dll").write_bytes(b"x")
    monkeypatch.setattr(registry_reads, "SYSTEM32", sys32)
    got = registry_reads.scan(
        {"HwSchMode": ["drivers/dxgkrnl.sys"], "GlobalTimerResolutionRequests": ["ntoskrnl.exe"],
         "DisableThrottling": ["dwmcore.dll", "missing.dll"]},
        registry_reads.every_binary(),
    )  # fmt: skip
    assert got["HwSchMode"] == [(str(Path("drivers/dxgkrnl.sys")), ["utf-16"])]
    assert got["GlobalTimerResolutionRequests"] == [("ntoskrnl.exe", ["ascii"])]
    assert got["DisableThrottling"] == []  # nowhere: Windows doesn't read it
    if sys.platform != "win32":
        assert registry_reads.main([]) == 2  # it reads Windows' own files: Windows only
