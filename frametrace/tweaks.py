"""System tweaks: Windows settings Frametrace can switch, measure and put back. Stdlib only.

Each tweak is a list of changes (a registry value, a service's start type, a power setting,
the power plan, a boot setting, a memory-manager feature). Before Frametrace changes anything
it saves exactly what was there, the value or the fact that there was none, in
``%APPDATA%\\Frametrace\\tweaks.json``, and Restore writes that back. Restoring never assumes
a Windows default.

Every capture records each tweak's state (``system.tweaks`` in result.json), so a run is
named after the tweak it changed and compares like any other one-change pair.

What is not here, on purpose: anything that turns off a security protection (CPU
mitigations, VBS and memory integrity, Defender, SEHOP), the network stack (PresentMon
measures frames, not ping), BIOS settings, per-device interrupt settings, settings of one
game (those belong in its skill) and anything that can't be put back exactly.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

STORE_PATH = Path(os.environ.get("APPDATA", Path.home())) / "Frametrace" / "tweaks.json"
SCRIPT_NAME = "restore-tweaks.cmd"
CREATE_NO_WINDOW = 0x08000000

# Tweak states as result.json records them (system.tweaks).
ON, OFF, CUSTOM, UNKNOWN, PENDING, MISSING = "on", "off", "custom", "unknown", "pending", "n/a"

BALANCED = "381b4222-f694-41f0-9685-ff5bb260df2e"
HIGH_PERFORMANCE = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
ULTIMATE = "e9a42b02-d5df-448d-aa00-03f14749eb61"
PLAN_NAMES = {
    BALANCED: "Balanced",
    HIGH_PERFORMANCE: "High performance",
    ULTIMATE: "Ultimate Performance",
}
SUB_PROCESSOR = "54533251-82be-4824-96c1-47b60b740d00"
SUB_PCIEXPRESS = "501a4d13-42af-4429-9fd1-a8218c268e20"
SUB_USB = "2a737441-1930-4402-8d77-b2bebba308a3"

HKLM, HKCU = "HKLM", "HKCU"
DWORD, SZ = 4, 1  # winreg.REG_DWORD, winreg.REG_SZ

KERNEL = r"SYSTEM\CurrentControlSet\Control\Session Manager\kernel"
MEMORY = r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management"
MMCSS = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"
GAME_CONFIG = r"System\GameConfigStore"
FILESYSTEM = r"SYSTEM\CurrentControlSet\Control\FileSystem"


class TweakError(Exception):
    """A tweak couldn't be switched or restored; the message says why, for the window."""


class NeedsAdmin(TweakError):
    """Windows refused the change: it needs administrator rights."""


# --- what a tweak changes --------------------------------------------------------------------
#
# Every change answers four questions through a backend (Windows, or a fake in the tests):
#   key       which underlying setting it is (two applied tweaks never share one)
#   snapshot  the exact state now, as JSON, so it can be written back
#   restore   write a snapshot back
#   current   the effective value now, to compare with the tweak's on and off values
#   set       switch it on or off


@dataclass(frozen=True)
class Reg:
    """One registry value. off=None deletes it; absent is what Windows uses when it's missing."""

    hive: str
    path: str
    name: str
    on: int | str
    off: int | str | None = None
    absent: int | str | None = None
    kind: int = DWORD

    @property
    def key(self) -> str:
        return f"reg:{self.hive}\\{self.path}\\{self.name}".lower()

    @property
    def admin(self) -> bool:
        return self.hive == HKLM

    def snapshot(self, b) -> dict:
        got = b.reg_get(self.hive, self.path, self.name)
        snap: dict = {"key_existed": b.reg_key_exists(self.hive, self.path)}
        if got is not None:
            snap["type"], snap["value"] = got[0], _jsonable(got[1])
        return snap

    def restore(self, b, snap: dict) -> None:
        if "type" in snap:
            b.reg_set(self.hive, self.path, self.name, snap["type"], _unjson(snap["value"]))
        else:
            b.reg_delete(self.hive, self.path, self.name)
            if not snap.get("key_existed", True):
                b.reg_delete_key_if_empty(self.hive, self.path)

    def current(self, b):
        got = b.reg_get(self.hive, self.path, self.name)
        return self.absent if got is None else got[1]

    def value(self, on: bool):
        if on:
            return self.on
        return self.absent if self.off is None else self.off

    def set(self, b, on: bool) -> None:
        v = self.on if on else self.off
        if v is None:
            b.reg_delete(self.hive, self.path, self.name)
        else:
            b.reg_set(self.hive, self.path, self.name, self.kind, v)


@dataclass(frozen=True)
class RegPair:
    """One ``name=value`` pair inside a ``a=1;b=0;`` string value (DirectX's user settings).

    The snapshot is the whole string, but restore puts back only this pair (set as it was, or
    removed), so two tweaks that set pairs of one value restore in any order. A value or key
    that didn't exist is removed again once nothing is left in it."""

    hive: str
    path: str
    name: str
    pair: str
    on: str
    off: str | None = None  # None: remove the pair, Windows decides

    @property
    def key(self) -> str:
        return f"pair:{self.hive}\\{self.path}\\{self.name}\\{self.pair}".lower()

    @property
    def admin(self) -> bool:
        return self.hive == HKLM

    def snapshot(self, b) -> dict:
        return Reg(self.hive, self.path, self.name, "", kind=SZ).snapshot(b)

    def restore(self, b, snap: dict) -> None:
        was = snap.get("value") if isinstance(snap.get("value"), str) else ""
        got = b.reg_get(self.hive, self.path, self.name)
        now = got[1] if got is not None and isinstance(got[1], str) else ""
        text = with_pair(now, self.pair, pairs(was).get(self.pair))
        if pairs(text) == pairs(was):
            Reg(self.hive, self.path, self.name, "", kind=SZ).restore(b, snap)  # exactly as was
        elif not text:  # nothing left: no value means Windows' defaults, as an empty one does
            b.reg_delete(self.hive, self.path, self.name)
        else:  # another tweak's pair is still set in it: keep that, put this one back
            b.reg_set(self.hive, self.path, self.name, snap.get("type", SZ), text)

    def same(self, b, snap: dict) -> bool:
        """This pair is as the snapshot had it (the rest of the string may have changed)."""
        was = snap.get("value") if isinstance(snap.get("value"), str) else ""
        return self.current(b) == pairs(was).get(self.pair)

    def current(self, b):
        got = b.reg_get(self.hive, self.path, self.name)
        if got is None or not isinstance(got[1], str):
            return None
        return pairs(got[1]).get(self.pair)

    def value(self, on: bool):
        return self.on if on else self.off

    def set(self, b, on: bool) -> None:
        got = b.reg_get(self.hive, self.path, self.name)
        text = got[1] if got is not None and isinstance(got[1], str) else ""
        b.reg_set(self.hive, self.path, self.name, SZ, with_pair(text, self.pair, self.value(on)))


def pairs(text: str) -> dict[str, str]:
    """'SwapEffectUpgradeEnable=1;VRROptimizeEnable=0;' -> {name: value}."""
    out = {}
    for part in text.split(";"):
        name, eq, value = part.partition("=")
        if eq and name.strip():
            out[name.strip()] = value.strip()
    return out


@dataclass(frozen=True)
class RegToken:
    """One flag in a compatibility-layer string ("~ DISABLEDXMAXIMIZEDWINDOWEDMODE RUNASADMIN"),
    the value Windows writes for the Compatibility tab of a program's Properties. Restore puts
    back only this flag; a value that didn't exist is removed once no flag is left."""

    hive: str
    path: str
    name: str
    token: str

    @property
    def key(self) -> str:
        return f"token:{self.hive}\\{self.path}\\{self.name}\\{self.token}".lower()

    @property
    def admin(self) -> bool:
        return self.hive == HKLM

    def snapshot(self, b) -> dict:
        return Reg(self.hive, self.path, self.name, "", kind=SZ).snapshot(b)

    def restore(self, b, snap: dict) -> None:
        was = snap.get("value") if isinstance(snap.get("value"), str) else ""
        got = b.reg_get(self.hive, self.path, self.name)
        now = got[1] if got is not None and isinstance(got[1], str) else ""
        want = [f for f in tokens(now) if f != self.token.upper()]
        if self.token.upper() in tokens(was):
            want.append(self.token.upper())
        if sorted(want) == sorted(tokens(was)):
            Reg(self.hive, self.path, self.name, "", kind=SZ).restore(b, snap)  # exactly as was
        else:  # the user changed other flags since: keep those
            self._write(b, self.token.upper() in tokens(was))

    def same(self, b, snap: dict) -> bool:
        was = snap.get("value") if isinstance(snap.get("value"), str) else ""
        return self.current(b) == (self.token.upper() in tokens(was))

    def current(self, b):
        got = b.reg_get(self.hive, self.path, self.name)
        text = got[1] if got is not None and isinstance(got[1], str) else ""
        return self.token.upper() in tokens(text)

    def value(self, on: bool):
        return on

    def set(self, b, on: bool) -> None:
        self._write(b, on)

    def _write(self, b, on: bool) -> None:
        got = b.reg_get(self.hive, self.path, self.name)
        text = got[1] if got is not None and isinstance(got[1], str) else ""
        flags = [f for f in tokens(text) if f != self.token.upper()]
        if on:
            flags.append(self.token.upper())
        if flags:
            b.reg_set(self.hive, self.path, self.name, SZ, "~ " + " ".join(flags))
        else:
            b.reg_delete(self.hive, self.path, self.name)


def tokens(text: str) -> list[str]:
    """'~ DISABLEDXMAXIMIZEDWINDOWEDMODE HIGHDPIAWARE' -> the flags, upper case, in order.
    The leading ~ (and the older $ and #) only say how the string was written."""
    return [t.upper() for t in text.split() if t not in ("~", "$", "#")]


def with_pair(text: str, name: str, value: str | None) -> str:
    """The string with one pair set (or removed, for None), every other pair kept in place."""
    items = pairs(text)
    if value is None:
        items.pop(name, None)
    else:
        items[name] = value
    return "".join(f"{k}={v};" for k, v in items.items())


@dataclass(frozen=True)
class Service:
    """A service's start type: auto, delayed-auto, demand or disabled (sc.exe's words)."""

    name: str
    on: str
    off: str

    @property
    def key(self) -> str:
        return f"service:{self.name}".lower()

    admin = True

    def snapshot(self, b) -> dict:
        return {"start": b.service_get(self.name)}

    def restore(self, b, snap: dict) -> None:
        if snap.get("start"):
            b.service_set(self.name, snap["start"])

    def current(self, b):
        return b.service_get(self.name)

    def value(self, on: bool):
        return self.on if on else self.off

    def set(self, b, on: bool) -> None:
        if b.service_get(self.name) is None:
            raise TweakError(f"The {self.name} service isn't installed on this PC.")
        b.service_set(self.name, self.value(on))


@dataclass(frozen=True)
class PowerSetting:
    """One setting of the active power plan, plugged in (AC). Off is the Balanced default."""

    subgroup: str
    setting: str
    on: int

    @property
    def key(self) -> str:
        return f"power:{self.subgroup}/{self.setting}"

    admin = True

    def snapshot(self, b) -> dict:
        scheme = b.power_active()
        return {"scheme": scheme, "ac": b.power_get(scheme, self.subgroup, self.setting)}

    def restore(self, b, snap: dict) -> None:
        if snap.get("ac") is None:
            return
        schemes = b.power_schemes()
        if schemes and snap["scheme"] not in schemes:
            return  # the plan is gone (removed by hand): nothing left to put back
        b.power_set(snap["scheme"], self.subgroup, self.setting, snap["ac"])
        if snap["scheme"] == b.power_active():
            b.power_set_active(snap["scheme"])  # re-apply so the change takes effect now

    def current(self, b):
        return b.power_get(b.power_active(), self.subgroup, self.setting)

    def value(self, on: bool):
        return self.on if on else ("default", self.subgroup, self.setting)

    def set(self, b, on: bool) -> None:
        scheme = b.power_active()
        if b.power_get(scheme, self.subgroup, self.setting) is None:
            raise TweakError("This PC's power plan doesn't have that setting.")
        v = self.on if on else b.power_default(self.subgroup, self.setting)
        if v is None:
            raise TweakError("Windows didn't say what that setting's default is.")
        b.power_set(scheme, self.subgroup, self.setting, v)
        b.power_set_active(scheme)


@dataclass(frozen=True)
class PowerPlan:
    """The active power plan. A plan Windows hides (Ultimate Performance) is added first."""

    on: str
    off: str = BALANCED

    key = "power:plan"
    admin = True

    def snapshot(self, b) -> dict:
        return {"scheme": b.power_active()}

    def restore(self, b, snap: dict) -> None:
        scheme = snap.get("scheme")
        if not scheme:
            return
        schemes = b.power_schemes()
        if schemes and scheme not in schemes:
            # the saved plan was removed by hand while another was active: Balanced instead
            if BALANCED not in schemes:
                return
            scheme = BALANCED
        b.power_set_active(scheme)

    def current(self, b):
        return b.power_active()

    def value(self, on: bool):
        return self.on if on else self.off

    def set(self, b, on: bool) -> str | None:
        """Activate the plan; returns the GUID of a plan it had to add (restore removes it)."""
        target = self.value(on)
        found = plan_installed(b, target)
        if found:
            b.power_set_active(found)
            return None
        made = b.power_duplicate(target)
        b.power_set_active(made)
        return made


def plan_installed(b, template: str) -> str | None:
    """The GUID of an installed plan that is this template: the GUID itself, or a copy that
    Frametrace or the user made from it (matched by its English name)."""
    schemes = b.power_schemes()
    if template in schemes:
        return template
    name = PLAN_NAMES.get(template, "").casefold()
    for guid, shown in schemes.items():
        if name and (shown or "").casefold() == name:
            return guid
    return None


def plan_matches(b, current: str | None, template: str, made: list[str]) -> bool:
    if current is None:
        return False
    if current == template or current in made:
        return True
    name = PLAN_NAMES.get(template, "").casefold()
    return bool(name) and (b.power_schemes().get(current) or "").casefold() == name


@dataclass(frozen=True)
class Boot:
    """A boot setting of the running Windows (bcdedit {current}). off=None deletes it."""

    name: str
    on: str

    @property
    def key(self) -> str:
        return f"boot:{self.name}".lower()

    admin = True

    def snapshot(self, b) -> dict:
        return {"value": b.boot_get(self.name)}

    def restore(self, b, snap: dict) -> None:
        b.boot_set(self.name, snap.get("value"))

    def current(self, b):
        v = b.boot_get(self.name)
        return v.casefold() if isinstance(v, str) else v

    def value(self, on: bool):
        return self.on.casefold() if on else None

    def set(self, b, on: bool) -> None:
        b.boot_set(self.name, self.on if on else None)


@dataclass(frozen=True)
class BootRemoved(Boot):
    """A boot setting an older tool forced, deleted so Windows decides again. On means
    it is gone; off is the forced value (Frametrace never forces it: off_known=False)."""

    on: str = "yes"

    def value(self, on: bool):
        return None if on else self.on.casefold()

    def set(self, b, on: bool) -> None:
        b.boot_set(self.name, None if on else self.on)


@dataclass(frozen=True)
class MMAgent:
    """A memory-manager feature (Enable-MMAgent / Disable-MMAgent): on means it is off."""

    feature: str  # MemoryCompression, PageCombining

    @property
    def key(self) -> str:
        return f"mmagent:{self.feature}".lower()

    admin = True

    def snapshot(self, b) -> dict:
        return {"enabled": b.mmagent_get(self.feature)}

    def restore(self, b, snap: dict) -> None:
        if snap.get("enabled") is not None:
            b.mmagent_set(self.feature, snap["enabled"])

    def current(self, b):
        return b.mmagent_get(self.feature)

    def value(self, on: bool):
        return not on

    def set(self, b, on: bool) -> None:
        b.mmagent_set(self.feature, not on)


def _jsonable(v):
    return {"hex": v.hex()} if isinstance(v, (bytes, bytearray)) else v


def _unjson(v):
    return bytes.fromhex(v["hex"]) if isinstance(v, dict) and "hex" in v else v


# --- the catalog -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Tweak:
    id: str  # stable: result.json, shared data and skills use it
    group: str
    setting: str  # what it is, for run names: "Core parking"
    on_word: str  # the setting's value when the tweak is on: "off"
    off_word: str  # ... and at Windows' default: "default"
    does: str  # what Frametrace changes, in one sentence
    claim: str  # what guides say it does: what the benchmark checks
    changes: tuple
    restart: bool = False
    note: str = ""  # the cost or risk
    source: str = ""
    documented: bool = True  # False: Microsoft doesn't document the value
    off_known: bool = True  # False: Windows' default isn't known, only restore goes back
    mirrors: str | None = None  # a sysinfo field that already records it (not diffed twice)
    avoid: tuple[str, ...] = ()  # GATES this tweak is not for: no switch on such a PC
    preset: bool = True  # False: a fix or an opt-in, never part of a preset

    @property
    def name(self) -> str:
        return f"{self.setting} {self.on_word}"

    @property
    def admin(self) -> bool:
        return any(c.admin for c in self.changes)

    @property
    def keys(self) -> list[str]:
        return [c.key for c in self.changes]

    def word(self, state: str) -> str:
        return {
            ON: self.on_word,
            OFF: self.off_word,
            CUSTOM: "custom",
            PENDING: "restart pending",
            MISSING: "not on this PC",
        }.get(state, "unknown")


MS_POWER = "https://learn.microsoft.com/windows-hardware/customize/power-settings/"
MS_MMCSS = "https://learn.microsoft.com/windows/win32/procthread/multimedia-class-scheduler-service"
MS_COMMANDS = "https://learn.microsoft.com/windows-server/administration/windows-commands/"

CATALOG: tuple[Tweak, ...] = (
    # --- power ---
    Tweak(
        "power_plan_high", "Power", "Power plan", "High performance", "Balanced",
        "Makes High performance the active power plan (added first if Windows hides it).",
        "Clocks stay high between frames, so frame times vary less.",
        (PowerPlan(HIGH_PERFORMANCE),), mirrors="power_plan",
        note="Uses more power at idle.",
        avoid=("dual_x3d", "laptop", "hybrid_win10"),
        source="https://bitsum.com/amd-x3d-ccd-affinity/",
    ),
    Tweak(
        "core_parking", "Power", "Core parking", "off", "default",
        "Sets the plan's minimum unparked cores to 100% (plugged in only).",
        "No core has to wake up when the game's threads need it.",
        (PowerSetting(SUB_PROCESSOR, "0cc5b647-c1df-4637-891a-dec35c318583", 100),),
        avoid=("dual_x3d", "laptop"),
        source=MS_POWER + "configure-processor-power-management-options",
    ),
    Tweak(
        "min_processor_state", "Power", "Minimum processor state", "100%", "default",
        "Sets the plan's minimum processor state to 100% (plugged in only).",
        "The CPU never drops to low clocks between frames.",
        (PowerSetting(SUB_PROCESSOR, "893dee8e-2bef-41e0-89c6-b55d0929964c", 100),),
        note="Uses more power at idle.",
        avoid=("dual_x3d", "laptop", "hybrid_win10"),
        source=MS_POWER + "configure-processor-power-management-options",
    ),
    Tweak(
        "pcie_aspm", "Power", "PCIe link power saving", "off", "default",
        "Sets the plan's PCI Express link state power management to off (plugged in only).",
        "The GPU and NVMe links never wait to wake up.",
        (PowerSetting(SUB_PCIEXPRESS, "ee12f906-d277-404b-b6da-e5fa1a576df5", 0),),
        avoid=("laptop",),
    ),
    Tweak(
        "usb_suspend", "Power", "USB selective suspend", "off", "default",
        "Sets the plan's USB selective suspend to disabled (plugged in only).",
        "Mice and headsets never resume from sleep mid-game.",
        (PowerSetting(SUB_USB, "48e6b7a6-50f5-4782-a5d4-53bb8f07e226", 0),),
        note="A fix for devices that drop out, more than a frame-time tweak.",
    ),
    # --- timers ---
    Tweak(
        "timer_global", "Timers", "Global timer requests", "on", "off",
        "Sets GlobalTimerResolutionRequests to 1: one app's timer request applies to all.",
        "Restores the pre-2004 behaviour some games rely on for steady pacing.",
        (Reg(HKLM, KERNEL, "GlobalTimerResolutionRequests", 1, absent=0),),
        restart=True,
        note="It doesn't raise the timer's resolution by itself. Uses more power.",
        avoid=("win11",),
        source="https://github.com/valleyofdoom/PC-Tuning/blob/main/docs/research.md",
    ),
    Tweak(
        "platform_clock", "Timers", "Forced platform clock", "removed", "forced",
        "Deletes useplatformclock and useplatformtick from the boot settings when an older "
        "tool forced them, so Windows picks its timer again.",
        "Forcing HPET as the clock makes every time read slower; tests measured lower FPS.",
        (BootRemoved("useplatformclock"), BootRemoved("useplatformtick")),
        restart=True, off_known=False, preset=False,
        note="A fix: on a PC where neither is set there is nothing to do, and Frametrace never "
        "forces them.",
        source="https://forums.guru3d.com/threads/another-look-at-hpet-high-precision-event-"
        "timer.368604/page-40",
    ),
    Tweak(
        "dynamic_tick", "Timers", "Dynamic tick", "off", "on",
        "Sets the boot option disabledynamictick to yes.",
        "The timer ticks at a fixed rate instead of skipping ticks when idle.",
        (Boot("disabledynamictick", "yes"),),
        restart=True,
        note="Uses more power at idle. Microsoft lists it as a debugging option.",
        avoid=("laptop",), preset=False,
        source="https://learn.microsoft.com/windows-hardware/drivers/devtest/bcdedit--set",
    ),
    # --- scheduling ---
    Tweak(
        "system_responsiveness", "Scheduling", "MMCSS reserve", "10%", "20%",
        "Sets SystemResponsiveness to 10, the lowest that counts (below 10 means 20).",
        "MMCSS tasks may use 90% of the CPU instead of 80%.",
        (Reg(HKLM, MMCSS, "SystemResponsiveness", 10, off=20, absent=20),),
        restart=True,
        note="Only threads registered with MMCSS gain, mostly audio.",
        source=MS_MMCSS,
    ),
    # --- graphics ---
    Tweak(
        "hags", "Graphics", "HAGS", "on", "off",
        "Sets HwSchMode: the GPU schedules its own work (hardware-accelerated GPU scheduling).",
        "Less CPU work per frame and a shorter queue.",
        (Reg(HKLM, r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode", 2, off=1,
             absent=UNKNOWN),),
        restart=True, mirrors="hags",
        note="Needs a GPU and driver that offer it; Windows 11 turns it on there by default. "
        "DLSS Frame Generation needs it.",
        source="https://devblogs.microsoft.com/directx/hardware-accelerated-gpu-scheduling/",
    ),
    Tweak(
        "game_mode", "Graphics", "Game Mode", "on", "off",
        "Sets AutoGameModeEnabled.",
        "Windows holds back updates and background work while a game runs.",
        (Reg(HKCU, r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 1, off=0, absent=1),),
        mirrors="game_mode",
        note="On by default; the switch is for a PC where it was turned off. A two-CCD X3D "
        "CPU needs it to steer games to the V-Cache cores.",
    ),
    Tweak(
        "game_capture", "Graphics", "Background recording", "off", "default",
        "Turns off Game Bar captures and background recording (AppCaptureEnabled, "
        "GameDVR_Enabled). Game Bar itself stays.",
        "Nothing records the game in the background.",
        (
            Reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\GameDVR",
                "AppCaptureEnabled", 0, absent=1),
            Reg(HKCU, GAME_CONFIG, "GameDVR_Enabled", 0, absent=1),
        ),
    ),
    Tweak(
        "windowed_optimizations", "Graphics", "Windowed optimizations", "on", "default",
        "Sets SwapEffectUpgradeEnable in DirectX's user settings: windowed DX10/11 games use "
        "the flip model.",
        "Windowed and borderless games get fullscreen latency.",
        (RegPair(HKCU, r"Software\Microsoft\DirectX\UserGpuPreferences",
                 "DirectXUserGlobalSettings", "SwapEffectUpgradeEnable", "1"),),
        avoid=("win11_22h2",),
        source="https://devblogs.microsoft.com/directx/"
        "optimizations-for-windowed-games-in-windows-11/",
    ),
    Tweak(
        "vrr_optimize", "Graphics", "VRR for games without it", "on", "default",
        "Sets VRROptimizeEnable in DirectX's user settings: DirectX 11 fullscreen games that "
        "don't support variable refresh get it.",
        "No tearing and no stutter below the refresh rate in older DX11 games.",
        (RegPair(HKCU, r"Software\Microsoft\DirectX\UserGpuPreferences",
                 "DirectXUserGlobalSettings", "VRROptimizeEnable", "1"),),
        note="Does nothing without a G-Sync or FreeSync display.",
        source="https://devblogs.microsoft.com/directx/os-variable-refresh-rate/",
    ),
    Tweak(
        "mpo", "Graphics", "Multiplane overlay", "off", "on",
        "Sets OverlayTestMode to 5, NVIDIA's documented way to turn multiplane overlay off.",
        "Fixes flicker and black screens some drivers have with MPO. A fix, not a speed-up.",
        (Reg(HKLM, r"SOFTWARE\Microsoft\Windows\Dwm", "OverlayTestMode", 5),),
        restart=True, preset=False,
        note="Windowed games lose independent flip. Reports say Windows 11 24H2 and later "
        "may ignore this value.",
        source="https://nvidia.custhelp.com/app/answers/detail/a_id/5157",
    ),
    # --- memory ---
    Tweak(
        "memory_compression", "Memory", "Memory compression", "off", "on",
        "Turns off memory compression (Disable-MMAgent -MemoryCompression).",
        "No CPU time spent compressing memory while the game runs.",
        (MMAgent("MemoryCompression"),),
        restart=True,
        note="With less RAM, Windows pages to disk sooner.",
        avoid=("ram_32",),
        source="https://learn.microsoft.com/powershell/module/mmagent/disable-mmagent",
    ),
    Tweak(
        "page_combining", "Memory", "Page combining", "off", "on",
        "Turns off page combining (Disable-MMAgent -PageCombining).",
        "No background scans for identical memory pages.",
        (MMAgent("PageCombining"),),
        restart=True,
        avoid=("ram_16",),
        source="https://learn.microsoft.com/powershell/module/mmagent/disable-mmagent",
    ),
    Tweak(
        "sysmain", "Memory", "SysMain", "disabled", "automatic",
        "Sets the SysMain service (formerly Superfetch) to disabled and stops it.",
        "No background preloading competes with the game for disk and memory.",
        (Service("SysMain", "disabled", "auto"),),
        note="Apps you use often may open slower.",
        avoid=("ram_16", "hdd"),
    ),
    # --- background ---
    Tweak(
        "search_indexer", "Background", "Search indexer", "disabled", "automatic (delayed)",
        "Sets the Windows Search service to disabled and stops it.",
        "No indexing bursts on the disk and CPU mid-game.",
        (Service("WSearch", "disabled", "delayed-auto"),),
        note="Start menu, Explorer and Outlook search get slower and less complete.",
        preset=False,
    ),
    Tweak(
        "background_apps", "Background", "Background apps", "off", "on",
        "Sets GlobalUserDisabled to 1: Store apps don't run in the background.",
        "Fewer processes wake up while the game runs.",
        (Reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications",
             "GlobalUserDisabled", 1, absent=0),),
        note="Only Store apps. Windows 11 has no switch for it any more; it may not read "
        "the value.",
    ),
    Tweak(
        "print_spooler", "Background", "Print Spooler", "disabled", "automatic",
        "Sets the Print Spooler service to disabled and stops it.",
        "One less service running.",
        (Service("Spooler", "disabled", "auto"),),
        note="You can't print, not even to PDF, until it's restored.",
        preset=False,
    ),
    Tweak(
        "ntfs_last_access", "Background", "NTFS last-access times", "off", "default",
        "Sets NtfsDisableLastAccessUpdate to 0x80000003 (off, managed by Windows).",
        "Reading a file never writes to the disk.",
        (Reg(HKLM, FILESYSTEM, "NtfsDisableLastAccessUpdate", 0x80000003, off=0x80000002),),
        restart=True,
        note="Matters for games on a hard disk. Backup and cleanup tools that read "
        "last-access times lose them.",
        source=MS_COMMANDS + "fsutil-behavior",
    ),
)  # fmt: skip


# Taken out after the safety review (docs/project/system-tweaks.md, "Safety review"): no gain
# shown, a value Windows isn't shown to read, a cost on common hardware, or a security
# overlap. Kept only so Restore and restore-tweaks.cmd can put back a PC that switched one,
# and so older captures still name them. Never offered, never switched on.
RETIRED: tuple[Tweak, ...] = (
    Tweak(
        "power_plan_ultimate", "Power", "Power plan", "Ultimate Performance", "Balanced",
        "Adds Windows' hidden Ultimate Performance plan if needed and makes it active.",
        "Removes the last power-saving waits that High performance keeps.",
        (PowerPlan(ULTIMATE),), mirrors="power_plan",
        note="Uses more power at idle. Restore removes the plan if Frametrace added it.",
    ),
    Tweak(
        "processor_idle", "Power", "Processor idle states", "off", "on",
        "Turns off processor idle (the plan's idle disable setting).",
        "Cores never sleep, so they never need to wake.",
        (PowerSetting(SUB_PROCESSOR, "5d76a2ca-e8c0-402f-a133-2158492d58ad", 1),),
        note="The CPU runs hot and draws full power all the time. Can lower boost clocks.",
        source=MS_POWER + "configure-processor-power-management-options",
    ),
    Tweak(
        "power_throttling", "Power", "Power throttling", "off", "on",
        "Sets PowerThrottlingOff to 1.",
        "Windows never runs a game's threads as background work on efficient clocks.",
        (Reg(HKLM, r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
             "PowerThrottlingOff", 1, absent=0),),
        restart=True,
    ),
    Tweak(
        "tsc_sync", "Timers", "TSC sync policy", "enhanced", "default",
        "Sets the boot option tscsyncpolicy to Enhanced.",
        "Cores agree on the time more tightly.",
        (Boot("tscsyncpolicy", "Enhanced"),),
        restart=True,
        source="https://learn.microsoft.com/windows-hardware/drivers/devtest/bcdedit--set",
    ),
    Tweak(
        "timer_coalescing", "Timers", "Timer coalescing", "off", "default",
        "Sets CoalescingTimerInterval to 0.",
        "Timers fire on time instead of being batched.",
        (Reg(HKLM, KERNEL, "CoalescingTimerInterval", 0),),
        restart=True, documented=False,
    ),
    Tweak(
        "foreground_boost", "Scheduling", "Foreground boost", "short, 3×", "default",
        "Sets Win32PrioritySeparation to 0x26: short time slices, the focused app gets 3×.",
        "The game's threads get the CPU sooner when something else runs.",
        (Reg(HKLM, r"SYSTEM\CurrentControlSet\Control\PriorityControl",
             "Win32PrioritySeparation", 0x26, off=2, absent=2),),
    ),
    Tweak(
        "mmcss_games", "Scheduling", "MMCSS game task", "high", "default",
        "Sets the Games task's Scheduling Category to High. Its GPU and SFIO priorities are "
        "left alone: Microsoft documents both as unused.",
        "Games that register with MMCSS get their threads scheduled first.",
        (Reg(HKLM, MMCSS + r"\Tasks\Games", "Scheduling Category", "High", off="Medium",
             absent="Medium", kind=SZ),),
        restart=True,
        note="Only affects games that register their threads with MMCSS.",
        source=MS_MMCSS,
    ),
    Tweak(
        "mmcss_lazy_mode", "Scheduling", "MMCSS lazy mode", "off", "default",
        "Sets NoLazyMode to 1.",
        "MMCSS checks its tasks at a fixed rate instead of when idle.",
        (Reg(HKLM, MMCSS, "NoLazyMode", 1, absent=0),),
        restart=True, documented=False,
    ),
    Tweak(
        "fullscreen_optimizations", "Graphics", "Fullscreen optimizations", "off", "default",
        "Sets the GameConfigStore values guides use to turn off fullscreen optimizations "
        "for every game.",
        "Exclusive fullscreen instead of a borderless window in disguise.",
        (
            Reg(HKCU, GAME_CONFIG, "GameDVR_FSEBehaviorMode", 2),
            Reg(HKCU, GAME_CONFIG, "GameDVR_HonorUserFSEBehaviorMode", 1),
            Reg(HKCU, GAME_CONFIG, "GameDVR_DXGIHonorFSEWindowsCompatible", 1),
        ),
        documented=False, off_known=False,
        note="Guides disagree whether Windows 11 still reads these values.",
    ),
    Tweak(
        "max_frame_latency", "Graphics", "DXGI frame latency", "1", "default",
        "Sets MaxFrameLatency under DXGI to 1.",
        "The CPU queues one frame ahead instead of up to three.",
        (Reg(HKLM, r"SOFTWARE\Microsoft\DXGI", "MaxFrameLatency", 1),),
        documented=False,
    ),
    Tweak(
        "flip_queue", "Graphics", "Hardware flip queue", "1", "default",
        "Sets HwFlipQueueLength to 1.",
        "One frame waits for the display instead of several.",
        (Reg(HKLM, r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwFlipQueueLength", 1),),
        restart=True, documented=False,
    ),
    Tweak(
        "dwm_throttling", "Graphics", "DWM throttling", "off", "default",
        "Sets DisableThrottling under DWM to 1.",
        "The desktop compositor never slows down behind a windowed game.",
        (Reg(HKCU, r"Software\Microsoft\Windows\DWM", "DisableThrottling", 1, absent=0),),
        documented=False,
    ),
    Tweak(
        "prefetcher", "Memory", "Prefetcher", "off", "on",
        "Sets EnablePrefetcher to 0.",
        "No background reads at launch.",
        (Reg(HKLM, MEMORY + r"\PrefetchParameters", "EnablePrefetcher", 0, off=3, absent=3),),
        restart=True,
        note="Windows and apps may start slower.",
    ),
    Tweak(
        "paging_executive", "Memory", "Paging executive", "off", "on",
        "Sets DisablePagingExecutive to 1: kernel code and drivers stay in RAM.",
        "No hitch when a driver's code was paged out.",
        (Reg(HKLM, MEMORY, "DisablePagingExecutive", 1, off=0, absent=0),),
        restart=True,
    ),
    Tweak(
        "large_system_cache", "Memory", "Large system cache", "on", "off",
        "Sets LargeSystemCache to 1, a server setting that keeps more file cache.",
        "Game files load from memory more often.",
        (Reg(HKLM, MEMORY, "LargeSystemCache", 1, off=0, absent=0),),
        restart=True,
        note="The cache can crowd out the game's own memory.",
    ),
    Tweak(
        "notifications", "Background", "Notification toasts", "off", "on",
        "Sets ToastEnabled to 0.",
        "No toast is drawn over the game.",
        (Reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\PushNotifications",
             "ToastEnabled", 0, absent=1),),
        note="You won't see any app's notifications.",
    ),
    Tweak(
        "auto_maintenance", "Background", "Automatic maintenance", "off", "on",
        "Sets MaintenanceDisabled to 1.",
        "Windows' scheduled maintenance never starts while you play.",
        (Reg(HKLM, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Schedule\Maintenance",
             "MaintenanceDisabled", 1, absent=0),),
        note="Defragmenting, updates and scans run less often: run them yourself.",
    ),
    Tweak(
        "visual_effects", "Background", "Visual effects", "best performance", "default",
        "Sets VisualFXSetting to 2 (adjust for best performance).",
        "Less work for the desktop compositor.",
        (Reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
             "VisualFXSetting", 2, absent=0),),
        note="Takes full effect after you sign out.",
    ),
    Tweak(
        "ntfs_short_names", "Background", "NTFS 8.3 names", "off", "default",
        "Sets NtfsDisable8dot3NameCreation to 1: new files get no short DOS name.",
        "Creating files (shader caches) is faster in big folders.",
        (Reg(HKLM, FILESYSTEM, "NtfsDisable8dot3NameCreation", 1, off=2),),
        restart=True,
        note="Only new files. Some old installers need short names.",
        source=MS_COMMANDS + "fsutil-8dot3name",
    ),
)  # fmt: skip

GROUPS = ("Power", "Timers", "Scheduling", "Graphics", "Memory", "Background")
BY_ID = {tw.id: tw for tw in (*CATALOG, *RETIRED)}
RETIRED_IDS = frozenset(tw.id for tw in RETIRED)


# --- per-game tweaks: set for one game's exe, as Windows' own per-app settings are -----------

LAYERS = r"Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers"
GPU_PREFS = r"Software\Microsoft\DirectX\UserGpuPreferences"
GAME_GROUP = "Per game"


@dataclass(frozen=True)
class GameTweak:
    """A tweak Windows keeps per program, made for one game's exe with bind(). The bound
    tweak's id is "<id>@<exe path>", so tweaks.json can put it back without the captures."""

    id: str
    setting: str
    on_word: str
    off_word: str
    does: str
    claim: str
    make: Callable[[str], tuple]  # exe path -> its changes
    note: str = ""
    source: str = ""
    avoid: tuple[str, ...] = ()

    def bind(self, path: str) -> Tweak:
        return Tweak(
            f"{self.id}@{path}", GAME_GROUP, self.setting, self.on_word, self.off_word,
            self.does, self.claim, self.make(path), note=self.note, source=self.source,
            avoid=self.avoid, preset=False,
        )  # fmt: skip


GAME_TWEAKS: tuple[GameTweak, ...] = (
    GameTweak(
        "game_fso", "Fullscreen optimizations", "off", "on",
        "Ticks Disable fullscreen optimizations in the game's Properties › Compatibility "
        "(the DISABLEDXMAXIMIZEDWINDOWEDMODE flag).",
        "Real exclusive fullscreen for a game that stutters or tears in Windows' borderless "
        "path.",
        lambda path: (RegToken(HKCU, LAYERS, path, "DISABLEDXMAXIMIZEDWINDOWEDMODE"),),
        note="Only for a game that misbehaves: Microsoft measured no difference for almost "
        "every game, and Alt-Tab and the Game Bar overlay work worse.",
        source="https://devblogs.microsoft.com/directx/demystifying-full-screen-optimizations/",
    ),
    GameTweak(
        "game_gpu", "GPU preference", "high performance", "let Windows decide",
        "Sets the game's GPU preference to high performance, as Settings › Display › Graphics "
        "does.",
        "The game runs on the dedicated GPU, not the integrated one.",
        lambda path: (RegPair(HKCU, GPU_PREFS, path, "GpuPreference", "2"),),
        note="Matters on a PC with two GPUs, a laptop's most of all.",
        source="https://devblogs.microsoft.com/directx/navigating-the-redesigned-graphics-"
        "settings-page/",
        avoid=("one_gpu",),
    ),
)  # fmt: skip
GAME_BY_ID = {g.id: g for g in GAME_TWEAKS}


def find(tweak_id: str) -> Tweak | None:
    """A catalog, retired or per-game tweak by id ("game_fso@C:\\...\\cs2.exe")."""
    if tweak_id in BY_ID:
        return BY_ID[tweak_id]
    base, at, path = tweak_id.partition("@")
    if at and path and base in GAME_BY_ID:
        return GAME_BY_ID[base].bind(path)
    return None


def game_tweaks(paths: list[str]) -> list[Tweak]:
    """Every per-game tweak, bound to each game's exe."""
    return [g.bind(path) for path in paths for g in GAME_TWEAKS]


# --- hardware gates: where a tweak is not for this PC --------------------------------------


@dataclass(frozen=True)
class Machine:
    """What the gates need to know about this PC. None: Windows didn't say."""

    x3d_dual: bool | None = None  # two L3 domains of different size, one 96 MB or more
    hybrid: bool | None = None  # cores of more than one efficiency class (Intel P and E)
    laptop: bool | None = None  # a system battery
    ram_gb: float | None = None  # installed, not usable
    ssd: bool | None = None  # the system drive has no seek penalty
    build: int | None = None  # Windows build: 19045 is Windows 10 22H2, 22000 Windows 11
    gpus: int | None = None  # hardware adapters DXGI lists (Microsoft's software one not counted)


def _below(v, limit):
    return None if v is None else v < limit


# name: (whether this PC is such a PC: True, False or None for unknown, the reason shown)
GATES = {
    "dual_x3d": (
        lambda m: m.x3d_dual,
        (
            "A two-CCD X3D CPU: AMD's driver steers games to the V-Cache cores through the "
            "Balanced plan and core parking."
        ),
    ),
    "laptop": (
        lambda m: m.laptop,
        "A laptop: this costs battery and heat, and Windows' own power plan handles it.",
    ),
    "hybrid_win10": (
        lambda m: None if m.hybrid is None else (m.hybrid and _below(m.build, 22000)),
        (
            "An Intel hybrid CPU on Windows 10: without Balanced, Windows places threads on "
            "P- and E-cores worse."
        ),
    ),
    "ram_32": (
        lambda m: _below(m.ram_gb, 32),
        "Under 32 GB of RAM, compression saves trips to the disk.",
    ),
    "ram_16": (
        lambda m: _below(m.ram_gb, 16),
        "Under 16 GB of RAM: it frees memory you need.",
    ),
    "hdd": (
        lambda m: None if m.ssd is None else not m.ssd,
        "Windows is on a hard disk, where preloading helps.",
    ),
    "win11": (
        lambda m: _below(m.build, 20348),
        "Needs Windows 11: Windows 10 doesn't read it.",
    ),
    "win11_22h2": (
        lambda m: _below(m.build, 22621),
        "Needs Windows 11 22H2 or later.",
    ),
    "one_gpu": (
        lambda m: _below(m.gpus, 2),
        "One GPU: Windows has nothing to choose from.",
    ),
}


# --- the X3D check: what AMD's driver needs to keep games on the V-Cache cores ---------------

PACKAGES = (
    r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel"
    r"\Repository\Packages"
)
X3D_SERVICE = "amd3dvcacheSvc"


def x3d_check(b) -> list[tuple[bool | None, str]]:
    """On a two-CCD X3D CPU: (holds, what Frametrace found and what to do) for each thing
    AMD's 3D V-Cache Performance Optimizer needs to park the other CCD while a game runs.
    None: Windows didn't say. Read-only; Frametrace switches none of it here."""
    try:
        plan = b.power_active()
        balanced = plan_matches(b, plan, BALANCED, [])
    except (TweakError, OSError):
        plan, balanced = None, None
    other = PLAN_NAMES.get((plan or "").lower(), "another plan")
    gm = _read(Reg(HKCU, r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 1, absent=1), b)
    try:
        names = b.reg_subkeys(HKCU, PACKAGES)
    except (TweakError, OSError):
        names = None
    bar = (
        None
        if names is None
        else any(n.lower().startswith("microsoft.xboxgamingoverlay_") for n in names)
    )
    try:
        running = b.service_running(X3D_SERVICE)
    except (TweakError, OSError):
        running = None
    checks = [
        (balanced, {
            True: "The power plan is Balanced, which the driver needs.",
            False: f"The power plan is {other}. The driver parks the second CCD only on "
            "Balanced: restore Frametrace's power tweaks, or pick Balanced in Power Options.",
            None: "Frametrace couldn't read the power plan. It should be Balanced.",
        }),
        (None if gm == UNKNOWN else gm == 1, {
            True: "Game Mode is on, so Windows tells the driver when a game runs.",
            False: "Game Mode is off. Switch it on under Graphics: without it the driver "
            "doesn't see the game.",
            None: "Frametrace couldn't read Game Mode. It should be on.",
        }),
        (bar, {
            True: "Xbox Game Bar is installed; it recognises the games.",
            False: "Xbox Game Bar isn't installed. Install it from the Microsoft Store: the "
            "driver relies on it to recognise games.",
            None: "Frametrace couldn't tell whether Xbox Game Bar is installed.",
        }),
        (bool(running), {
            True: "AMD's 3D V-Cache Performance Optimizer service is running.",
            False: "AMD's 3D V-Cache Performance Optimizer service is stopped. Reinstall AMD's "
            "chipset driver, or start the service." if running is False else
            "Frametrace couldn't find AMD's 3D V-Cache Performance Optimizer service. Install "
            "AMD's chipset driver: it brings the driver and its service.",
        }),
    ]  # fmt: skip
    return [(ok, words[ok]) for ok, words in checks]


def gate(tw: Tweak, m: Machine | None) -> str | None:
    """Why this tweak is not for this PC, or None. An unknown answer doesn't gate here: the
    switch stays, and presets leave the tweak out (gate_unknown)."""
    m = m or Machine()
    for name in tw.avoid:
        test, why = GATES[name]
        if test(m):
            return why
    return None


def gate_unknown(tw: Tweak, m: Machine | None) -> bool:
    m = m or Machine()
    return any(GATES[name][0](m) is None for name in tw.avoid)


# --- presets: several tweaks, measured together, applied in one go -------------------------


@dataclass(frozen=True)
class Preset:
    """Tweaks that measured better together for a goal: one Apply, one Restore. Users don't
    benchmark each tweak; the test queue (Melvin's, behind the test_queue setting) does, and
    a preset lists only tweaks his runs showed helping, with what they showed."""

    id: str  # stable, like a tweak's
    name: str  # "Steadier frame times"
    goal: str | None  # the goal it serves (goals.GOALS key), None for every goal
    tweaks: tuple[str, ...]
    measured: str  # one line: what the runs showed, on which PC, game and scene


# Filled from Melvin's queue runs (docs/project/system-tweaks.md, "Presets"). Empty until
# then, and the page shows no presets.
PRESETS: tuple[Preset, ...] = ()


def preset_state(p: Preset, tweak_states: dict) -> str:
    """on (every tweak it can switch is on), off (none is) or partly."""
    usable = [t for t in p.tweaks if tweak_states.get(t) != MISSING]
    on = [t for t in usable if tweak_states.get(t) == ON]
    if usable and len(on) == len(usable):
        return ON
    return "partly" if on else OFF


def preset_switch(p: Preset, tweak_states: dict, m: Machine | None = None) -> list[str]:
    """The preset's tweaks Apply switches on: not on yet, on this PC, a catalog tweak that may
    be in a preset, and not gated for this PC (nor unknown for a gate it has)."""
    out = []
    for t in p.tweaks:
        tw = BY_ID.get(t)
        if tw is None or t in RETIRED_IDS or not tw.preset:
            continue
        if tweak_states.get(t) in (ON, MISSING) or gate(tw, m) or gate_unknown(tw, m):
            continue
        out.append(t)
    return out


def preset_restore(p: Preset, store: Store) -> list[str]:
    """The preset's tweaks Restore puts back: the ones Frametrace switched. A tweak that was
    on before Frametrace touched it stays on."""
    return [t for t in p.tweaks if t in store.applied]


def get(tweak_id: str) -> Tweak:
    tw = find(tweak_id)
    if tw is None:
        raise TweakError(f"No tweak called {tweak_id!r}.")
    return tw


# --- the store: what Frametrace changed and what was there before ----------------------------


@dataclass
class Store:
    """tweaks.json: {"version": 1, "applied": {id: {"at", "saved": {key: snap}, "made"}},
    "changed": {id: time}}. A tweak stays in "applied" until it is restored."""

    applied: dict = field(default_factory=dict)
    changed: dict = field(default_factory=dict)
    path: Path | None = None

    @classmethod
    def load(cls, path: Path | None = None) -> Store:
        path = path or STORE_PATH
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        return cls(dict(data.get("applied") or {}), dict(data.get("changed") or {}), path)

    def save(self) -> None:
        """Written before Windows is touched, through a temp file, so a crash never loses
        the values to restore."""
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        data = {"version": 1, "applied": self.applied, "changed": self.changed}
        tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)
        write_restore_script(self, self.path.with_name(SCRIPT_NAME))

    def holder(self, key: str) -> str | None:
        """The applied tweak that holds this setting's saved value."""
        for tid, entry in self.applied.items():
            if key in (entry.get("saved") or {}):
                return tid
        return None


def boot_time() -> float:
    """When Windows started (seconds since the epoch). 0 where unknown."""
    if sys.platform != "win32":
        return 0.0
    import ctypes

    try:
        ms = ctypes.windll.kernel32.GetTickCount64
        ms.restype = ctypes.c_ulonglong
        return time.time() - ms() / 1000
    except (OSError, AttributeError):
        return 0.0


# --- reading state ---------------------------------------------------------------------------


def _read(change, b):
    try:
        return change.current(b)
    except NeedsAdmin:
        return UNKNOWN
    except (TweakError, OSError):
        return UNKNOWN


def _wanted(change, b, on: bool):
    v = change.value(on)
    if isinstance(v, tuple) and v and v[0] == "default":  # a power setting's default
        try:
            return b.power_default(v[1], v[2])
        except (TweakError, OSError):
            return UNKNOWN
    return v


def state(tw: Tweak, b, store: Store | None = None, booted: float | None = None) -> str:
    """on, off, custom (neither), unknown (Windows wouldn't say), pending (changed since
    Windows started and needs a restart) or n/a (the service or setting isn't on this PC)."""
    entry = (store.applied.get(tw.id) if store else None) or {}
    if store and tw.restart:
        booted = boot_time() if booted is None else booted
        if booted and store.changed.get(tw.id, 0) > booted:
            return PENDING
    ons, offs = [], []
    for c in tw.changes:
        cur = _read(c, b)
        if cur == UNKNOWN:
            return ON if entry.get("on") is True else UNKNOWN
        if cur is None and isinstance(c, (Service, PowerSetting, MMAgent)):
            return MISSING
        if isinstance(c, PowerPlan):
            made = entry.get("made") or []
            ons.append(plan_matches(b, cur, c.on, made))
            offs.append(plan_matches(b, cur, c.off, []))
            continue
        ons.append(cur == _wanted(c, b, True))
        offs.append(cur == _wanted(c, b, False))
    if all(ons):
        return ON
    if all(offs):
        return OFF
    return CUSTOM


def states(b, store: Store | None = None) -> dict[str, str]:
    """Every tweak's state, for result.json's system.tweaks."""
    booted = boot_time()
    return {tw.id: state(tw, b, store, booted) for tw in CATALOG}  # not RETIRED ones


def changes(a: dict, b: dict) -> list[tuple[str, str, str]]:
    """(setting, A, B) for tweaks whose state differs between two captures' system.tweaks.
    Only tweaks both captures know; not ones a sysinfo field already diffs; never 'unknown'."""
    out = []
    for tid, va in a.items():
        vb = b.get(tid)
        if vb is None or va == vb or UNKNOWN in (va, vb):
            continue
        tw = BY_ID.get(tid) or (GAME_BY_ID[tid].bind("") if tid in GAME_BY_ID else None)
        if tw is None:
            out.append((tid, va, vb))
        elif tw.mirrors is None:
            out.append((_named(tw), tw.word(va), tw.word(vb)))
    return out


def _named(tw: Tweak) -> str:
    return f"{tw.setting} (this game)" if tw.group == GAME_GROUP else tw.setting


def active(tweak_states: dict) -> list[tuple[str, str]]:
    """(setting, value) for the tweaks that are on, custom or waiting for a restart in one
    capture, in catalog order; ones a sysinfo field already shows are left out."""
    out = []
    for tw in (*CATALOG, *(g.bind("") for g in GAME_TWEAKS)):
        st = tweak_states.get(tw.id.removesuffix("@"))
        if tw.mirrors is None and st in (ON, CUSTOM, PENDING):
            out.append((_named(tw), tw.word(st)))
    return out


# --- switching and restoring -----------------------------------------------------------------


def conflict(tw: Tweak, store: Store) -> str | None:
    """Another applied tweak holding one of this tweak's settings."""
    for key in tw.keys:
        other = store.holder(key)
        if other and other != tw.id:
            return other
    return None


def switch(tw: Tweak, on: bool, b, store: Store) -> None:
    """Switch a tweak on (or to Windows' default with on=False), saving what was there the
    first time Frametrace touches it. Raises NeedsAdmin when Windows refuses."""
    if tw.id in RETIRED_IDS:
        raise TweakError(f"{tw.setting} was taken out of Frametrace: Restore puts it back.")
    if not on and not tw.off_known:
        raise TweakError(f"Windows' default for {tw.setting} isn't known: use Restore.")
    other = conflict(tw, store)
    if other:
        raise TweakError(f"{get(other).name} changes the same setting. Restore it first.")
    first = tw.id not in store.applied
    if not first:
        moved = plan_moved(tw, b, store)
        if moved:
            raise TweakError(moved)
    if first:
        saved = {c.key: c.snapshot(b) for c in tw.changes}
        store.applied[tw.id] = {"at": time.time(), "saved": saved, "made": [], "on": on}
        store.save()
    entry = store.applied[tw.id]
    entry["on"] = on
    done = 0
    try:
        for c in tw.changes:
            made = c.set(b, on)
            done += 1
            if made:
                entry["made"] = [*entry.get("made", []), made]
    except TweakError:
        if first and done == 0:  # nothing changed: forget the snapshot
            store.applied.pop(tw.id, None)
        else:  # part of it changed: keep the snapshot so Restore can undo it
            store.changed[tw.id] = time.time()
        store.save()
        raise
    store.changed[tw.id] = time.time()
    store.save()


def plan_moved(tw: Tweak, b, store: Store) -> str | None:
    """Why an applied tweak can't be switched again: its power settings were saved for
    another plan than the active one, and a switch would change a plan nothing saved."""
    saved = (store.applied.get(tw.id) or {}).get("saved") or {}
    for c in tw.changes:
        if isinstance(c, PowerSetting):
            scheme = (saved.get(c.key) or {}).get("scheme")
            if scheme and scheme != b.power_active():
                return (
                    f"The power plan changed since Frametrace switched {tw.setting}. "
                    "Restore it first."
                )
    return None


def plan_users(tw: Tweak, store: Store) -> list[str]:
    """Applied tweaks whose saved power settings belong to a plan this tweak added: they
    have to be put back before Restore removes that plan."""
    made = set((store.applied.get(tw.id) or {}).get("made") or [])
    out = []
    for tid, entry in store.applied.items():
        if tid == tw.id or not made:
            continue
        for snap in (entry.get("saved") or {}).values():
            if isinstance(snap, dict) and "ac" in snap and snap.get("scheme") in made:
                out.append(tid)
                break
    return out


def restore(tw: Tweak, b, store: Store) -> None:
    """Write back what was there before Frametrace first switched this tweak."""
    entry = store.applied.get(tw.id)
    if not entry:
        return
    users = plan_users(tw, store)
    if users:
        names = ", ".join(get(t).name if find(t) else t for t in users)
        raise TweakError(f"{names} changed the plan {tw.setting} added. Restore that first.")
    saved = entry.get("saved") or {}
    for c in reversed(tw.changes):
        if c.key in saved:
            c.restore(b, saved[c.key])
    for guid in entry.get("made") or []:
        if b.power_active() != guid:
            b.power_delete(guid)
    store.applied.pop(tw.id, None)
    store.changed[tw.id] = time.time()
    store.save()


def restore_all(b, store: Store, done: list[str] | None = None) -> list[str]:
    """Restore every tweak Frametrace changed, newest first. Returns their ids; `done` fills
    as it goes, so a caller still knows what was restored when one fails."""
    done = [] if done is None else done
    for tid in newest_first(store):
        tw = find(tid)
        if tw is not None:
            restore(tw, b, store)
            done.append(tid)
    return done


def reconcile(b, store: Store) -> list[str]:
    """Forget applied tweaks whose settings are already back as saved (restored by the
    restore script, or by hand). Returns their ids."""
    gone = []
    for tid in list(store.applied):
        tw = find(tid)
        saved = store.applied[tid].get("saved") or {}
        if tw is None:
            continue
        try:
            same = all(_back(c, b, saved.get(c.key)) for c in tw.changes)
        except (TweakError, OSError):
            continue
        if same and not (store.applied[tid].get("made")):
            store.applied.pop(tid)
            gone.append(tid)
    if gone:
        store.save()
    return gone


def _back(c, b, saved: dict | None) -> bool:
    """This change's setting is back as saved. A pair or a flag looks only at itself: the
    rest of its string may belong to another tweak or to the user."""
    if saved is None:
        return False
    if isinstance(c, (RegPair, RegToken)):
        return c.same(b, saved)
    return _same(c.snapshot(b), saved)


def _same(now: dict, saved: dict | None) -> bool:
    """A setting is back as saved; an empty registry key left behind doesn't count."""
    if saved is None:
        return False
    strip = lambda d: {k: v for k, v in d.items() if k != "key_existed"}
    return strip(now) == strip(saved)


# --- the restore script ----------------------------------------------------------------------


def _q(s: str) -> str:
    """Quote for a .cmd line: cmd.exe expands %NAME% even inside quotes, so % doubles."""
    return '"' + s.replace('"', '""').replace("%", "%%") + '"'


def restore_lines(tw: Tweak, entry: dict) -> list[str]:
    """cmd.exe lines that put this tweak's saved values back without Frametrace."""
    out = []
    saved = entry.get("saved") or {}
    for c in reversed(tw.changes):
        snap = saved.get(c.key)
        if snap is None:
            continue
        if isinstance(c, (Reg, RegPair, RegToken)):
            where = _q(f"{c.hive}\\{c.path}")
            if "type" in snap:
                kind = {DWORD: "REG_DWORD", SZ: "REG_SZ"}.get(snap["type"])
                if kind is None:
                    out.append(f"rem {c.name}: a value of type {snap['type']}; restore it by hand")
                    continue
                out.append(
                    f"reg add {where} /v {_q(c.name)} /t {kind} /d {_q(str(snap['value']))} /f"
                )
            else:
                out.append(f"reg delete {where} /v {_q(c.name)} /f")
        elif isinstance(c, Service) and snap.get("start"):
            out.append(f"sc config {c.name} start= {snap['start']}")
        elif isinstance(c, PowerSetting) and snap.get("ac") is not None:
            out.append(
                f"powercfg /setacvalueindex {snap['scheme']} {c.subgroup} {c.setting} {snap['ac']}"
            )
            out.append(f"powercfg /setactive {snap['scheme']}")
        elif isinstance(c, PowerPlan) and snap.get("scheme"):
            out.append(f"powercfg /setactive {snap['scheme']}")
        elif isinstance(c, Boot):
            if snap.get("value") is None:
                out.append(f"bcdedit /deletevalue {{current}} {c.name}")
            else:
                out.append(f"bcdedit /set {{current}} {c.name} {snap['value']}")
        elif isinstance(c, MMAgent) and snap.get("enabled") is not None:
            verb = "Enable" if snap["enabled"] else "Disable"
            out.append(f'powershell -NoProfile -Command "{verb}-MMAgent -{c.feature}"')
    for guid in entry.get("made") or []:
        out.append(f"powercfg /delete {guid}")
    return out


def write_restore_script(store: Store, path: Path) -> None:
    """restore-tweaks.cmd next to tweaks.json: every saved value as a command, for a PC where
    Frametrace won't start. Deleted when nothing is applied."""
    if not store.applied:
        try:
            path.unlink()
        except OSError:
            pass
        return
    lines = [
        "@echo off",
        "rem Frametrace: puts back every Windows setting Frametrace changed.",
        "rem Right-click > Run as administrator, then restart Windows.",
        "rem Frametrace notices on its next start that the settings are back.",
    ]
    order = sorted(store.applied, key=lambda tid: -store.applied[tid].get("at", 0))
    for tid in order:
        tw = find(tid)
        if tw is None:
            continue
        game = tid.partition("@")[2]
        lines.append(f"rem {tw.name}" + (f" for {game}" if game else ""))
        lines.extend(restore_lines(tw, store.applied[tid]))
    lines.append("echo Done. Restart Windows to finish.")
    lines.append("pause")
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))  # cmd.exe line ends


# --- Windows -----------------------------------------------------------------------------------


def _run(args: list[str], timeout: float = 30) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        errors="replace",  # console code page, not UTF-8
        timeout=timeout,
        check=False,
        creationflags=CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )


SERVICE_STARTS = {2: "auto", 3: "demand", 4: "disabled"}
BCD_LINE = re.compile(r"^(\w+)\s+(.+?)\s*$")


class WindowsBackend:
    """The real thing: winreg, sc.exe, the power API (powrprof), bcdedit, PowerShell."""

    def __init__(self) -> None:
        import winreg

        self.winreg = winreg
        self.hives = {HKLM: winreg.HKEY_LOCAL_MACHINE, HKCU: winreg.HKEY_CURRENT_USER}
        self._boot: dict | None = None
        self._mm: dict | None = None

    # registry
    def _open(self, hive: str, path: str, write: bool = False, create: bool = False):
        w = self.winreg
        access = (w.KEY_SET_VALUE | w.KEY_QUERY_VALUE) if write else w.KEY_READ
        try:
            if create:
                return w.CreateKeyEx(self.hives[hive], path, 0, access | w.KEY_WOW64_64KEY)
            return w.OpenKey(self.hives[hive], path, 0, access | w.KEY_WOW64_64KEY)
        except PermissionError as e:
            raise NeedsAdmin(str(e)) from None

    def reg_key_exists(self, hive: str, path: str) -> bool:
        try:
            with self._open(hive, path):
                return True
        except FileNotFoundError:
            return False

    def reg_get(self, hive: str, path: str, name: str):
        try:
            with self._open(hive, path) as k:
                value, kind = self.winreg.QueryValueEx(k, name)
                return kind, value
        except FileNotFoundError:
            return None

    def reg_set(self, hive: str, path: str, name: str, kind: int, value) -> None:
        with self._open(hive, path, write=True, create=True) as k:
            try:
                self.winreg.SetValueEx(k, name, 0, kind, value)
            except PermissionError as e:
                raise NeedsAdmin(str(e)) from None

    def reg_delete(self, hive: str, path: str, name: str) -> None:
        try:
            with self._open(hive, path, write=True) as k:
                self.winreg.DeleteValue(k, name)
        except FileNotFoundError:
            pass
        except PermissionError as e:
            raise NeedsAdmin(str(e)) from None

    def reg_delete_key_if_empty(self, hive: str, path: str) -> None:
        try:
            with self._open(hive, path) as k:
                subkeys, values, _ = self.winreg.QueryInfoKey(k)
            if not subkeys and not values:
                self.winreg.DeleteKeyEx(self.hives[hive], path, self.winreg.KEY_WOW64_64KEY, 0)
        except (FileNotFoundError, NeedsAdmin, PermissionError):
            pass

    # services
    def reg_subkeys(self, hive: str, path: str) -> list[str] | None:
        """The key's subkey names, or None when it can't be opened."""
        try:
            with self._open(hive, path) as k:
                out, i = [], 0
                while True:
                    try:
                        out.append(self.winreg.EnumKey(k, i))
                    except OSError:
                        return out
                    i += 1
        except (OSError, TweakError):
            return None

    def service_running(self, name: str) -> bool | None:
        """Whether a service runs now; None when it isn't installed or Windows won't say."""
        import ctypes
        from ctypes import wintypes

        class STATUS(ctypes.Structure):
            _fields_ = [(f, wintypes.DWORD) for f in
                        ("type", "state", "accepted", "exit", "svc_exit", "check", "wait")]  # fmt: skip

        adv = ctypes.WinDLL("advapi32", use_last_error=True)
        adv.OpenSCManagerW.restype = adv.OpenServiceW.restype = ctypes.c_void_p
        adv.OpenSCManagerW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
        adv.OpenServiceW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, wintypes.DWORD]
        adv.QueryServiceStatus.argtypes = [ctypes.c_void_p, ctypes.POINTER(STATUS)]
        adv.CloseServiceHandle.argtypes = [ctypes.c_void_p]
        scm = adv.OpenSCManagerW(None, None, 0x0001)  # SC_MANAGER_CONNECT
        if not scm:
            return None
        try:
            svc = adv.OpenServiceW(scm, name, 0x0004)  # SERVICE_QUERY_STATUS
            if not svc:
                return None
            try:
                st = STATUS()
                if not adv.QueryServiceStatus(svc, ctypes.byref(st)):
                    return None
                return st.state == 4  # SERVICE_RUNNING
            finally:
                adv.CloseServiceHandle(svc)
        finally:
            adv.CloseServiceHandle(scm)

    def service_get(self, name: str) -> str | None:
        got = self.reg_get(HKLM, rf"SYSTEM\CurrentControlSet\Services\{name}", "Start")
        if got is None:
            return None
        start = SERVICE_STARTS.get(got[1], str(got[1]))
        delayed = self.reg_get(
            HKLM, rf"SYSTEM\CurrentControlSet\Services\{name}", "DelayedAutostart"
        )
        return "delayed-auto" if start == "auto" and delayed and delayed[1] == 1 else start

    def service_set(self, name: str, start: str) -> None:
        r = _run(["sc.exe", "config", name, "start=", start])
        if r.returncode == 5:
            raise NeedsAdmin(r.stdout.strip())
        if r.returncode != 0:
            raise TweakError(f"sc config {name}: {(r.stdout or r.stderr).strip()}")
        _run(["sc.exe", "stop" if start == "disabled" else "start", name])  # best effort

    # power (powrprof)
    def _power(self):
        import ctypes

        return ctypes, ctypes.windll.powrprof

    def _guid(self, s: str):
        ctypes, _ = self._power()
        return (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(s).bytes_le)

    def _check(self, rc: int, what: str) -> None:
        if rc == 5:
            raise NeedsAdmin(what)
        if rc:
            raise TweakError(f"{what}: Windows error {rc}")

    def power_active(self) -> str:
        ctypes, pp = self._power()
        p = ctypes.c_void_p()
        self._check(pp.PowerGetActiveScheme(None, ctypes.byref(p)), "active power plan")
        try:
            return str(uuid.UUID(bytes_le=ctypes.string_at(p.value, 16)))
        finally:
            ctypes.windll.kernel32.LocalFree(p)

    def power_set_active(self, scheme: str) -> None:
        _, pp = self._power()
        self._check(pp.PowerSetActiveScheme(None, self._guid(scheme)), "set power plan")

    def power_get(self, scheme: str, sub: str, setting: str) -> int | None:
        ctypes, pp = self._power()
        v = ctypes.c_ulong()
        rc = pp.PowerReadACValueIndex(
            None, self._guid(scheme), self._guid(sub), self._guid(setting), ctypes.byref(v)
        )
        return None if rc else v.value

    def power_default(self, sub: str, setting: str) -> int | None:
        ctypes, pp = self._power()
        v = ctypes.c_ulong()
        rc = pp.PowerReadACDefaultIndex(
            None, self._guid(BALANCED), self._guid(sub), self._guid(setting), ctypes.byref(v)
        )
        return None if rc else v.value

    def power_set(self, scheme: str, sub: str, setting: str, value: int) -> None:
        _, pp = self._power()
        rc = pp.PowerWriteACValueIndex(
            None, self._guid(scheme), self._guid(sub), self._guid(setting), int(value)
        )
        self._check(rc, "power setting")

    def power_duplicate(self, template: str) -> str:
        ctypes, pp = self._power()
        p = ctypes.c_void_p()
        rc = pp.PowerDuplicateScheme(None, self._guid(template), ctypes.byref(p))
        self._check(rc, "add plan")
        try:
            return str(uuid.UUID(bytes_le=ctypes.string_at(p.value, 16)))
        finally:
            ctypes.windll.kernel32.LocalFree(p)

    def power_delete(self, scheme: str) -> None:
        _, pp = self._power()
        pp.PowerDeleteScheme(None, self._guid(scheme))  # best effort

    def power_schemes(self) -> dict[str, str]:
        ctypes, pp = self._power()
        out = {}
        buf = (ctypes.c_byte * 16)()
        for i in range(64):
            size = ctypes.c_ulong(16)
            if pp.PowerEnumerate(None, None, None, 16, i, buf, ctypes.byref(size)):  # ACCESS_SCHEME
                break
            guid = str(uuid.UUID(bytes_le=bytes(buf)))
            name_size = ctypes.c_ulong(0)
            pp.PowerReadFriendlyName(None, buf, None, None, None, ctypes.byref(name_size))
            name = ""
            if name_size.value:
                nbuf = ctypes.create_string_buffer(name_size.value)
                if not pp.PowerReadFriendlyName(
                    None, buf, None, None, nbuf, ctypes.byref(name_size)
                ):
                    name = nbuf.raw.decode("utf-16-le", "replace").rstrip("\x00")
            out[guid] = name
        return out

    # boot (bcdedit needs administrator rights even to read)
    def _boot_values(self) -> dict:
        if self._boot is None:
            if not is_admin():
                raise NeedsAdmin("bcdedit")
            r = _run(["bcdedit", "/enum", "{current}"])
            if r.returncode != 0:
                raise NeedsAdmin((r.stdout or r.stderr).strip())
            values = {}
            for line in r.stdout.splitlines():
                m = BCD_LINE.match(line)
                if m:
                    values[m.group(1).casefold()] = m.group(2)
            self._boot = values
        return self._boot

    def boot_get(self, name: str) -> str | None:
        return self._boot_values().get(name.casefold())

    def boot_set(self, name: str, value: str | None) -> None:
        args = (
            ["bcdedit", "/set", "{current}", name, value]
            if value is not None
            else ["bcdedit", "/deletevalue", "{current}", name]
        )
        r = _run(args)
        self._boot = None
        if r.returncode != 0:
            text = (r.stdout or r.stderr).strip()
            if value is None and "not found" in text.casefold():
                return
            if "denied" in text.casefold():
                raise NeedsAdmin(text)
            raise TweakError(f"bcdedit: {text}")

    # memory manager (Get-MMAgent needs administrator rights)
    def mmagent_get(self, feature: str) -> bool | None:
        if self._mm is None:
            if not is_admin():
                raise NeedsAdmin("Get-MMAgent")
            r = _run(
                [
                    "powershell", "-NoProfile", "-Command",
                    (
                        "Get-MMAgent | Select-Object MemoryCompression, PageCombining"
                        " | ConvertTo-Json -Compress"
                    ),
                ],
                timeout=30,
            )  # fmt: skip
            try:
                self._mm = json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else {}
            except ValueError:
                self._mm = {}
            if not self._mm:
                raise NeedsAdmin("Get-MMAgent")
        v = self._mm.get(feature)
        return bool(v) if v is not None else None

    def mmagent_set(self, feature: str, enabled: bool) -> None:
        verb = "Enable" if enabled else "Disable"
        r = _run(["powershell", "-NoProfile", "-Command", f"{verb}-MMAgent -{feature}"])
        self._mm = None
        if r.returncode != 0:
            text = (r.stderr or r.stdout).strip()
            if "denied" in text.casefold():
                raise NeedsAdmin(text)
            raise TweakError(f"{verb}-MMAgent: {text}")


def _cpu_topology() -> tuple[bool | None, bool | None]:
    """(x3d_dual, hybrid) from GetLogicalProcessorInformationEx: the cores' efficiency classes
    and the L3 caches' sizes."""
    import ctypes

    k32 = ctypes.windll.kernel32
    size = ctypes.c_ulong(0)
    k32.GetLogicalProcessorInformationEx(0xFFFF, None, ctypes.byref(size))  # RelationAll
    if not size.value:
        return None, None
    buf = ctypes.create_string_buffer(size.value)
    if not k32.GetLogicalProcessorInformationEx(0xFFFF, buf, ctypes.byref(size)):
        return None, None
    return parse_topology(buf.raw[: size.value])


def parse_topology(raw: bytes) -> tuple[bool | None, bool | None]:
    """SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX records: Relationship, Size, then the union.
    A core (0) has its EfficiencyClass at byte 9; a cache (2) its Level at 8, size at 12."""
    import struct

    classes, l3 = set(), []
    off = 0
    while off + 8 <= len(raw):
        rel, size = struct.unpack_from("<II", raw, off)
        if size < 8:
            break
        if rel == 0 and off + 10 <= len(raw):
            classes.add(raw[off + 9])
        elif rel == 2 and off + 16 <= len(raw) and raw[off + 8] == 3:
            l3.append(struct.unpack_from("<I", raw, off + 12)[0])
        off += size
    if not classes:
        return None, None
    mb = [n / 2**20 for n in l3]
    dual = len(mb) >= 2 and max(mb) >= 96 and min(mb) < max(mb)
    return dual, len(classes) > 1


def _laptop() -> bool | None:
    """A system battery (GetSystemPowerStatus: BatteryFlag 128 is none, 255 unknown)."""
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [
            ("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte),
            ("saver", ctypes.c_ubyte), ("life", ctypes.c_ulong), ("full", ctypes.c_ulong),
        ]  # fmt: skip

    st = Status()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)) or st.flag == 255:
        return None
    return st.flag != 128


def _ram_gb() -> float | None:
    import ctypes

    kb = ctypes.c_ulonglong(0)
    if not ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kb)):
        return None
    return kb.value / 2**20


def _system_ssd() -> bool | None:
    """Whether the system drive has no seek penalty (IOCTL_STORAGE_QUERY_PROPERTY with
    StorageDeviceSeekPenaltyProperty), as Windows itself tells an SSD from a hard disk.
    Opened with no access rights, so it works without administrator rights."""
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.windll.kernel32
    k32.CreateFileW.restype = wintypes.HANDLE
    drive = os.environ.get("SystemDrive", "C:")
    h = k32.CreateFileW(f"\\\\.\\{drive}", 0, 3, None, 3, 0, None)  # share rw, open
    if not h or h == wintypes.HANDLE(-1).value:
        return None
    try:
        query = (ctypes.c_ulong * 3)(7, 0, 0)  # PropertyId, QueryType, AdditionalParameters
        out = (ctypes.c_ulong * 3)()  # Version, Size, IncursSeekPenalty (a BOOLEAN)
        got = ctypes.c_ulong(0)
        ok = k32.DeviceIoControl(
            wintypes.HANDLE(h), 0x2D1400, query, 12, out, 12, ctypes.byref(got), None
        )
        if not ok or got.value < 9:
            return None
        return not (out[2] & 0xFF)
    finally:
        k32.CloseHandle(wintypes.HANDLE(h))


def detect() -> Machine:
    """This PC, for the gates. Off Windows, or where a probe fails, its answer is None."""
    if sys.platform != "win32":
        return Machine()
    found: dict = {}
    probes = (
        (("x3d_dual", "hybrid"), _cpu_topology), (("laptop",), _laptop),
        (("ram_gb",), _ram_gb), (("ssd",), _system_ssd),
    )  # fmt: skip
    for names, fn in probes:
        try:
            got = fn()
        except (OSError, AttributeError, ValueError):
            continue
        values = got if len(names) > 1 else (got,)
        found.update(zip(names, values))
    try:
        found["build"] = sys.getwindowsversion().build
    except AttributeError:
        pass
    try:
        found["gpus"] = _gpu_count()
    except (OSError, AttributeError, ValueError):
        pass
    return Machine(**found)


def _gpu_count() -> int | None:
    """Hardware GPUs as DirectX lists them (CreateDXGIFactory1, EnumAdapters1): the list
    Windows' per-app GPU preference chooses from. Microsoft's software adapter doesn't count.
    A laptop's dedicated GPU counts even with no display on it."""
    import ctypes
    from ctypes import wintypes

    class LUID(ctypes.Structure):
        _fields_ = [("low", wintypes.DWORD), ("high", ctypes.c_long)]

    class DESC1(ctypes.Structure):  # DXGI_ADAPTER_DESC1
        _fields_ = [
            ("description", ctypes.c_wchar * 128), ("vendor", ctypes.c_uint),
            ("device", ctypes.c_uint), ("subsys", ctypes.c_uint), ("revision", ctypes.c_uint),
            ("video_mem", ctypes.c_size_t), ("system_mem", ctypes.c_size_t),
            ("shared_mem", ctypes.c_size_t), ("luid", LUID), ("flags", ctypes.c_uint),
        ]  # fmt: skip

    class GUID(ctypes.Structure):
        _fields_ = [("d1", ctypes.c_ulong), ("d2", ctypes.c_ushort), ("d3", ctypes.c_ushort),
                    ("d4", ctypes.c_ubyte * 8)]  # fmt: skip

    def method(obj, index, *argtypes):
        vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(vtbl[index])

    u = uuid.UUID("770aae78-f26f-4dba-a829-253c83d1b387")  # IID_IDXGIFactory1
    iid = GUID(u.fields[0], u.fields[1], u.fields[2], (ctypes.c_ubyte * 8)(*u.bytes[8:]))
    factory = ctypes.c_void_p()
    dxgi = ctypes.WinDLL("dxgi")
    if dxgi.CreateDXGIFactory1(ctypes.byref(iid), ctypes.byref(factory)) != 0:
        return None
    n = 0
    try:
        enum = method(factory, 12, ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p))  # EnumAdapters1
        i = 0
        while i < 16:
            adapter = ctypes.c_void_p()
            if enum(factory, i, ctypes.byref(adapter)) != 0:  # DXGI_ERROR_NOT_FOUND: the end
                break
            i += 1
            try:
                desc = DESC1()
                if method(adapter, 10, ctypes.POINTER(DESC1))(adapter, ctypes.byref(desc)) == 0:
                    software = desc.flags & 2 or desc.vendor == 0x1414  # Microsoft's
                    n += not software
            finally:
                method(adapter, 2)(adapter)  # Release
    finally:
        method(factory, 2)(factory)
    return n


def backend():
    """The Windows backend, or None on another OS."""
    return WindowsBackend() if sys.platform == "win32" else None


def probe() -> dict[str, str] | None:
    """Every tweak's state on this PC, for a capture. None off Windows."""
    b = backend()
    if b is None:
        return None
    return states(b, Store.load())


def probe_x3d() -> list[tuple[bool | None, str]] | None:
    """The X3D check on this PC (x3d_check), None off Windows."""
    b = backend()
    return None if b is None else x3d_check(b)


def probe_games(paths: list[str], b=None, store: Store | None = None) -> dict[str, str]:
    """Each per-game tweak's state for these games' exes, keyed by its bound id."""
    b = b or backend()
    if b is None or not paths:
        return {}
    store = store or Store.load()
    booted = boot_time()
    return {tw.id: state(tw, b, store, booted) for tw in game_tweaks(paths)}


def game_states(path: str | None, b=None) -> dict[str, str]:
    """The captured game's per-game tweaks, keyed without the path ("game_fso"), for its
    result.json's system.tweaks: so runs are named after them and aren't baselines."""
    if not path:
        return {}
    got = probe_games([path], b)
    return {tid.partition("@")[0]: st for tid, st in got.items()}


# --- elevation ---------------------------------------------------------------------------------


def is_admin() -> bool:
    from frametrace.presentmon import is_admin as admin

    return admin()


RESULT_NAME = "tweaks-result.json"


def run_elevated(args: list[str], timeout: float = 120) -> dict:
    """Run ``python -m frametrace tweaks ARGS`` as administrator (one UAC prompt) and wait.
    Returns its result: {"ok": bool, "error": str, "done": [ids]}. The helper gets this
    user's tweaks.json (--store): a standard user who approves UAC with an administrator's
    password runs it as that administrator, whose APPDATA and HKCU are not this user's."""
    import ctypes
    from ctypes import wintypes

    result = STORE_PATH.with_name(RESULT_NAME)
    try:
        result.unlink()
    except OSError:
        pass

    class SHELLEXECUTEINFOW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", wintypes.HWND),
            ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR),
            ("lpParameters", wintypes.LPCWSTR), ("lpDirectory", wintypes.LPCWSTR),
            ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE),
            ("lpIDList", ctypes.c_void_p), ("lpClass", wintypes.LPCWSTR),
            ("hkeyClass", wintypes.HKEY), ("dwHotKey", wintypes.DWORD),
            ("hIcon", wintypes.HANDLE), ("hProcess", wintypes.HANDLE),
        ]  # fmt: skip

    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    params = subprocess.list2cmdline(
        ["-m", "frametrace", "tweaks", *args, "--store", str(STORE_PATH), "--result", str(result)]
    )
    info = SHELLEXECUTEINFOW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = 0x00000040  # SEE_MASK_NOCLOSEPROCESS
    info.lpVerb = "runas"
    info.lpFile = str(pyw if pyw.exists() else exe)
    info.lpParameters = params
    info.lpDirectory = str(Path(__file__).resolve().parent.parent)
    info.nShow = 0
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info)):
        return {"ok": False, "error": "Windows didn't get administrator rights (UAC declined)."}
    ctypes.windll.kernel32.WaitForSingleObject(info.hProcess, int(timeout * 1000))
    ctypes.windll.kernel32.CloseHandle(info.hProcess)
    try:
        return json.loads(result.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ok": False, "error": "The administrator helper didn't report back."}


# --- command line: python -m frametrace tweaks ... ---------------------------------------------


def execute(action: str, ids: list[str], every: bool = False, b=None, store=None, m=None) -> dict:
    """Switch (on, off) or restore tweaks: {"ok", "error", "done": [ids]}. Stops at the
    first error; what was done before it stays done (and restorable). A tweak gated for this
    PC (`m`, detected when not given) is never switched on."""
    b = b or backend()
    store = store or Store.load()
    outcome: dict = {"ok": True, "error": "", "done": []}
    if b is None:
        return {"ok": False, "error": "Tweaks work on Windows only.", "done": []}
    if action == "on" and m is None:
        m = detect()
    try:
        if action == "restore" and every:
            restore_all(b, store, outcome["done"])
        else:
            for tid in ids:
                tw = get(tid)
                if action == "restore":
                    restore(tw, b, store)
                elif action in ("on", "off"):
                    why = gate(tw, m) if action == "on" else None
                    if why:
                        raise TweakError(f"{tw.setting} is not for this PC. {why}")
                    switch(tw, action == "on", b, store)
                else:
                    raise TweakError(f"Unknown action {action!r}.")
                outcome["done"].append(tid)
    except NeedsAdmin:
        outcome.update(ok=False, error="Windows needs administrator rights for this.")
    except (TweakError, OSError) as e:
        outcome.update(ok=False, error=str(e))
    return outcome


def newest_first(store: Store) -> list[str]:
    return sorted(store.applied, key=lambda tid: -store.applied[tid].get("at", 0))


def split_admin(action: str, ids: list[str], every: bool, store: Store) -> tuple[list, list]:
    """(the ids this user's process does, the ids the administrator helper does). HKCU tweaks
    always run in this process, so they land in this user's registry even when the helper
    runs as another account; no tweak mixes HKCU with a change that needs an administrator."""
    if action == "restore" and every:
        ids = [t for t in newest_first(store) if find(t)]
    mine = [t for t in ids if not get(t).admin]
    theirs = [t for t in ids if get(t).admin]
    return mine, theirs


def run(action: str, ids: list[str], every: bool = False) -> dict:
    """execute(), with the changes that need an administrator going through the helper (one
    UAC prompt) when Frametrace isn't elevated."""
    if sys.platform != "win32" or is_admin():
        return execute(action, ids, every)
    mine, theirs = split_admin(action, ids, every, Store.load())
    outcome: dict = {"ok": True, "error": "", "done": []}
    if mine:
        outcome = execute(action, mine)
    if theirs and outcome["ok"]:
        helper = run_elevated([action, *theirs])
        outcome = {
            "ok": bool(helper.get("ok")),
            "error": helper.get("error", ""),
            "done": [*outcome["done"], *(helper.get("done") or [])],
        }
    return outcome


def cli(argv: list[str]) -> int:
    """list | on ID... | off ID... | restore ID... | restore --all  [--result FILE]"""
    import argparse

    ap = argparse.ArgumentParser(prog="frametrace tweaks")
    ap.add_argument("action", nargs="?", default="list", choices=["list", "on", "off", "restore"])
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--all", action="store_true", help="restore every tweak Frametrace changed")
    ap.add_argument("--result", help=argparse.SUPPRESS)  # where the elevated helper reports
    ap.add_argument("--store", help=argparse.SUPPRESS)  # the user's tweaks.json, for the helper
    args = ap.parse_args(argv)
    b = backend()
    if b is None:
        print("Tweaks work on Windows only.")
        return 1
    store = Store.load(Path(args.store) if args.store else None)
    if args.action == "list":
        reconcile(b, store)
        booted = boot_time()
        for group in GROUPS:
            print(group)
            for tw in (t for t in CATALOG if t.group == group):
                st = state(tw, b, store, booted)
                mark = "*" if tw.id in store.applied else " "
                print(f" {mark} {tw.id:26} {tw.word(st):22} {tw.name}")
        print("* changed by Frametrace; restore puts back what was there")
        return 0
    outcome = execute(args.action, args.ids, args.all, b, store)
    if args.result:
        Path(args.result).write_text(json.dumps(outcome), encoding="utf-8")
    if not outcome["ok"]:
        print(outcome["error"])
    return 0 if outcome["ok"] else 1
