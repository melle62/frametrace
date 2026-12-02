# System tweaks: switch, measure, put back

Melvin's ask (2026-12-01): the next step for the app is the system side. Windows tweaks with
quick apply and remove, built into Frametrace, and every tweak benchmarked. His decisions the
same night:

- **No security tweaks.** Nothing that turns off a protection: CPU mitigations
  (Spectre/Meltdown), VBS and memory integrity, Defender, SEHOP, kernel patches. Not switched
  and not added to the catalog (memory integrity stays recorded as before).
- **No network tweaks for now.** PresentMon measures frames, not ping, so Frametrace can't
  benchmark the TCP/IP stack, NIC offloads or DNS. They come back only with a way to measure
  them (a ping test).
- **A guided test queue**, not just switches: Frametrace switches one tweak, the user records
  the benchmark, Frametrace puts it back and moves on, restarts of Windows included.

And later that day:

- **The test queue is Melvin's.** Users don't benchmark each tweak: the queue shows only with
  `"test_queue": true` in `%APPDATA%\Frametrace\settings.json` (or while a queue runs).
- **Users get presets**: several tweaks applied in one go, chosen from Melvin's benchmarks
  ("Presets" below). They keep the switch on every tweak, too.
- **The safety review** (15:05): check the deep-research review posted on PR #44 against its
  sources and apply what holds up: removals, hardware gates, corrections ("Safety review"
  below). No security tweaks also means no `notifications` (it hides Defender and Windows
  Security alerts) and no `auto_maintenance` (it stops scheduled scans). HKCU tweaks run
  unelevated, and the helper gets the user's `tweaks.json` (`--store`).
- **Build the review's additions; Melvin runs the registry trace** (17:18): per-game tweaks,
  VRR for older games, the forced platform clock fix, the Do Not Disturb pointer and the X3D
  check ("Additions" below); he runs `tools/registry_reads.py` and Process Monitor ("Registry
  reads" below).
- **Test tweaks without a game** (14:00): a game is a noisy instrument for effects under 1%, and
  a GPU benchmark can't see CPU-side changes. Frametrace has its own quick system test, and the
  queue runs it unattended ("The quick test" below). A game benchmark confirms what it finds.

## How it works

**The catalog** is `frametrace/tweaks.py` `CATALOG`: 20 tweaks in six groups (Power, Timers,
Scheduling, Graphics, Memory, Background), down from 39 after the safety review. `python -m frametrace tweaks` lists them with their
state on this PC. Each tweak is a list of changes of six kinds: a registry value (or one
`name=value` pair inside DirectX's settings string), a service's start type, a setting of the
active power plan (through the power API, so hidden settings work), the active power plan
(High performance is added when Windows hides it), a boot setting (`bcdedit {current}`) and
a memory-manager feature (`Enable/Disable-MMAgent`). Every tweak says what it changes, what
guides claim it does (the claim the benchmark checks), what it costs, whether it needs a
restart, and whether Microsoft documents the value at all. The wording is Frametrace's own,
from Microsoft's documentation (and NVIDIA's for multiplane overlay) where it exists.

What a catalog tweak must be:

1. Applied from Windows with no third-party tool and no BIOS.
2. Put back exactly (see Restore). Nothing that deletes files, resets a stack or moves the
   page file.
3. Able to change what Frametrace measures (frame times, FPS, PC latency): no cosmetic
   settings (context menus, widgets, file extensions), no input feel (mouse acceleration).
4. Not one game's setting: per-game launch options and config files belong in the game's
   skill. Per-exe Windows settings (an exe's priority, its fullscreen-optimizations flag) are a
   follow-up.
5. Not a security protection and not the network stack (Melvin's decisions above).
6. Not per device: MSI mode and interrupt affinity are written under one device's instance
   path, and a wrong value can stop that device from starting. Kernel watchdog values (DPC
   watchdog, lock-violation handling) are left out for the same reason.

Some values guides repeat do nothing by Microsoft's own documentation: `SystemResponsiveness`
below 10 counts as 20, and the Games task's `GPU Priority` and `SFIO Priority` are documented
as unused. Frametrace sets `SystemResponsiveness` to 10 (the lowest that counts) and leaves the
unused values alone. The undocumented values the first catalog carried to measure them
(`MaxFrameLatency`, `HwFlipQueueLength`, `CoalescingTimerInterval`, `NoLazyMode`, DWM
throttling, the fullscreen-optimization flags) were taken out in the safety review: traces show
Windows doesn't read most of them, and none showed a gain anywhere.

**State.** Each tweak reads as on, off (Windows' default), custom (neither), unknown (Windows
won't say: `bcdedit` and `Get-MMAgent` need administrator rights, so without them a boot or
memory tweak reads unknown unless Frametrace switched it), pending (changed since Windows
started and needs a restart) or n/a (the service or power setting isn't on this PC).

**Switch and restore.** The first time Frametrace touches a tweak it saves the exact state of
every setting the tweak changes (the value and its type, or that there was none, and whether
the registry key existed) in `%APPDATA%\Frametrace\tweaks.json`, written before Windows is
changed. Restore writes that back, never an assumed default; a plan Frametrace added is
removed. A tweak that was on before Frametrace saw it switches to Windows' default (off) only
when that default is known. Two tweaks that change the same setting can't both be applied. A power setting is saved for the plan that was active when Frametrace first
switched it: while it is applied, Frametrace won't switch it again on another plan (a plan no
one saved), and Restore won't remove a plan Frametrace added while a setting saved on that
plan is still applied (`tweaks.plan_moved`, `tweaks.plan_users`). Next to `tweaks.json`, `restore-tweaks.cmd` holds every saved value as
a `reg`/`sc`/`powercfg`/`bcdedit`/PowerShell line, for a PC where Frametrace won't start; on its
next start Frametrace notices restored settings and forgets them (`tweaks.reconcile`).

**Administrator rights.** HKLM values, services, the power plan, boot and memory settings need
them; HKCU values (Game Mode, background recording, windowed optimizations, background apps)
don't, and no tweak mixes the two (a test checks). When the window isn't elevated, HKCU tweaks
switch in the window's own process, and the rest run through `python -m frametrace tweaks
on|off|restore ID… --store <the user's tweaks.json>` as administrator (one UAC prompt for the
lot), which reports in `tweaks-result.json` beside it (`tweaks.run`, `split_admin`). So a
standard user who approves UAC with an administrator's password still gets the HKCU change in
their own registry and the saved values in their own `tweaks.json` and `restore-tweaks.cmd`.
The queue panel offers Run as administrator to answer once; that restarts the whole window
elevated, so with a separate administrator account it runs as that account (a known limit:
use the per-switch prompt there).

**Hardware gates** (`tweaks.GATES`, `Tweak.avoid`, `tweaks.detect`). Each tweak names the PCs
it is not for; Frametrace reads this PC once when the page opens: the cores' efficiency
classes and the L3 caches (`GetLogicalProcessorInformationEx`: Intel hybrid; a two-CCD X3D has
two L3 domains of different size, one 96 MB or more), a system battery
(`GetSystemPowerStatus`), installed RAM (`GetPhysicallyInstalledSystemMemory`), whether the
system drive has a seek penalty (`IOCTL_STORAGE_QUERY_PROPERTY`, Windows' own SSD test) and the
build. A gated tweak reads "not for this PC" with the reason and has no switch; the helper
refuses to switch it on too (`execute`). A gate Windows didn't answer leaves the switch, but a
preset never applies that tweak (`preset_switch`, tested). Tweaks marked `preset=False` are a
fix or an opt-in and never go in a preset: multiplane overlay, dynamic tick, the search
indexer and the Print Spooler.

**Every capture records every tweak's state** (`system.tweaks` in result.json, an id → state
map; older captures have none). So a run is named after the tweak it changed ("Core parking
default → off"), Compare and bundles see the change, the report's system section lists the
tweaks that are on (`Tweaks: Core parking: off | …`), and the System tab shows them as Windows
settings. Tweaks that mirror an existing field (power plan, HAGS, Game Mode) aren't listed
twice.

## Presets (`tweaks.PRESETS`)

A preset is a name, the goal it serves (a `goals.GOALS` key, or none for every goal), its
tweaks and one line on what was measured. Apply switches on every one of its tweaks that isn't
on yet, in one call (one UAC prompt); Restore puts back the ones Frametrace switched, so a
tweak that was on before Frametrace touched it stays on. The page shows the Presets panel
above the groups only when `PRESETS` has any; it ships empty.

How presets get filled:

1. Melvin runs the test queue over the catalog on his PC (one benchmark, the runs per step he
   picks). Each tweak lands against the baseline, ranked for the goal on the baseline page.
2. A tweak goes into a goal's preset only when it beat the baseline by more than the compare
   noise band for that goal (`summary`'s bands: 1% for average FPS, 3% for 1% lows, 3%/5% for
   PC latency) and "Baseline again" stayed within the band (no drift). A tweak that cost
   anything on another goal is named in the measured line.
3. A PR adds the presets to `tweaks.PRESETS`, each `measured` line naming the PC, game, scene,
   runs and result, like a skill's measured numbers. `tests/test_tweaks.py` checks every
   preset names real tweaks and never two that change the same setting.
4. Later, community data confirms or corrects them across PCs: `docs/tweak-data.md`, which
   the daily aggregate fills from shared quick tests and from game benchmark pairs in which
   only one tweak changed (`usable_for_tweaks`).

## The quick test (`frametrace/systest.py`)

`python -m frametrace systest` (and the queue's Quick test mode) measures what the tweaks claim
to change, with no game: 12 s, in its own process so the window's thread can't disturb it.

| Metric | What it reads | Tweaks it should move |
|---|---|---|
| `sleep_mean`, `sleep_p99` | how long `Sleep(1)` really takes with a 1 ms timer request (as games ask) | dynamic tick, global timer requests |
| `wake_p50`, `wake_p99` | how late a thread wakes after a high-resolution timer set 1 ms ahead fires (µs) | core parking, minimum processor state, PCIe link power saving |
| `work_p50` | a fixed piece of CPU work per frame (ms) | the power plan, minimum processor state, boost |
| `pace_p99` | how late each frame of a 240 Hz loop starts after its deadline (ms) | background work (SysMain, indexer), MMCSS |

Every metric is lower-is-better. A tweak is **better** on a metric only when every one of its
runs beat every baseline run, **worse** when every one lost, and **same** otherwise: no noise
band to guess, and the more runs, the stronger the claim: with 3 runs a side chance alone
separates them 10% of the time, with 5 under 1% (2 in 252). Quick mode defaults to 5 runs
(`testqueue.QUICK_RUNS`); across 20 tweaks and six metrics, 3 runs would flag about 12 changes
by chance, 5 about one. The queue's last step tests the baseline again; if the
wake-up, work or pacing metrics moved, the panel says the PC drifted.

What it can't see: DPC and ISR times (LatencyMon shows them), anything on the GPU (HAGS, MPO,
windowed optimizations), the boost Windows gives the focused window (the test runs in a
background process), a cross-process timer request (global timer requests changes what one
app's request does to the others), and the network. Those tweaks read "no clear change" here
and need the benchmark mode.

A preset's rule stays: it lists tweaks that showed in frame times. The quick test narrows the
list (drop what moves nothing, confirm the rest in the benchmark), it doesn't replace it.

When a quick queue finishes, the window saves every test, the comparisons and the text to
`Documents\Frametrace\system-tests\<time>-tweaks.json`. Copy results copies the text. After a
restart of Windows the test waits until 90 s after start, so startup work doesn't read as a
tweak's cost.

## What the page remembers

When a queue finishes (or is stopped), each tweak it finished keeps its result in
`%APPDATA%\Frametrace\tweak-results.json` (`testqueue.remember`): the mode, runs, the step's
label, a verdict (better, worse, mixed or same) and one line. In quick mode the line is what
moved (`systest.summary_line`); in benchmark mode it's the goal's deciding metric against the
baseline, as the baseline page ranks it. Each tweak's row then reads `Tested 1 Dec · quick
test, 5 runs · Timer wake-up delay, 99th percentile 61 → 40 µs (−34%, better)`, each group's
header counts `· 2 tested`, and Copy tweaks carries the lines. A result from another CPU or GPU
than the PC has now reads `Tested on another CPU or GPU …`. A newer test of a tweak replaces
the older one.

## The test queue (`frametrace/testqueue.py`)

Melvin's tool for measuring tweaks, behind the `test_queue` setting. Test with **Quick test**
(the default: each step runs the system test itself, no game, no one at the PC) or
**Benchmark** (each step waits for the runs he records with the hotkey).

1. The user ticks tweaks, picks runs per step (2, 3 or 5) and has a benchmark tag in the rail.
2. **Baseline:** N runs with everything as it is. They become a bundle and a baseline layer.
3. **Each tweak:** Frametrace switches it (on, or to Windows' default when it was already on),
   waits for a restart when the tweak needs one, counts N runs, and puts it back. Putting one
   back and switching the next happen before the same restart, so a restart tweak costs one
   restart, not two. A tweak Frametrace had already switched before the queue started is put
   back by switching it again, not by Restore, so the user's own switch stays and Restore still
   knows the original (`Queue.held`, `Queue.put_back`).
4. **Baseline again:** N runs at the end, bound to the first baseline: if it moved, the PC
   drifted during the session, and small results deserve less trust.
5. Open results: the baseline page ranks every tweak against the baseline for the goal.

A run counts only when it carries the queue's benchmark tag, is the same game as the first
run, and its recorded tweak states are what the step needs (the tweak switched, every other
tested tweak as it started). Otherwise the panel says why and the run is left alone. Counted
runs get `user.bundle` (the step's first run), `user.baseline` (the first baseline run),
`user.label` and `user.benchmark`. The queue is saved in `%APPDATA%\Frametrace\queue.json`
after every step; Restart now writes a RunOnce entry so Frametrace opens itself after the
restart and carries on. Stop puts back a tweak the queue switched.

## Safety review (2026-12-01)

A deep-research review (posted on PR #44) asked of every tweak: is it safe, on which hardware,
and what do public measurements show. Melvin asked for what holds up to be applied. Each
finding was checked against its source where the source could be reached; "checked" below
means the source was read and says so. The "not read" verdicts rest on registry-access traces
from Windows 10 (djdallmann's, no build named): a ProcMon boot trace on the dev PC (26H2)
would settle them for current Windows, and is Melvin's to run.

| id | Verdict | Gate or change | Source |
|---|---|---|---|
| power_plan_high | Kept, gated | not on a two-CCD X3D, a laptop, or Intel hybrid on Windows 10 | [Bitsum X3D guide](https://bitsum.com/amd-x3d-ccd-affinity/), [Alois Kraus on hybrid CPUs](https://aloiskraus.wordpress.com/2024/02/08/hybrid-cpu-performance-on-windows-10-and-11/) |
| power_plan_ultimate | Removed | no gain shown over High performance; leaves a copied plan | none found |
| core_parking | Kept, gated | not on a two-CCD X3D (parking is the steering) or a laptop; AC only | [HWBusters on 7950X3D parking](https://hwbusters.com/cpu/amd-ryzen-9-7950x3d-core-parking-problem-solution/3/) |
| min_processor_state | Kept, gated | as High performance; AC only | none |
| processor_idle | Removed | heat and power; Ryzen loses boost when no core reaches C6 | [Level1Techs on C6](https://forum.level1techs.com/t/ryzen-and-disabling-c6-c-state-the-curse-of-c6/153167) |
| pcie_aspm | Kept, gated | not on a laptop; AC only | none |
| usb_suspend | Kept | a fix for devices that drop out; AC only | none |
| power_throttling | Removed | the focused game isn't throttled; on Intel hybrid it keeps background work off the E-cores | [ThreadPilot EcoQoS test](https://github.com/PrimeBuild-pc/ThreadPilot/issues/66) |
| timer_global | Kept, gated | Windows 11 / Server 2022 or later (build 20348); wording: it doesn't raise resolution by itself | checked: [valleyofdoom research](https://github.com/valleyofdoom/PC-Tuning/blob/main/docs/research.md) |
| dynamic_tick | Kept, never in a preset | not on a laptop; Microsoft lists it as a debugging option | [bcdedit /set](https://learn.microsoft.com/windows-hardware/drivers/devtest/bcdedit--set) |
| tsc_sync | Removed | Windows uses "default", not "enhanced"; no gain shown | checked: valleyofdoom (kernel debugger reads) |
| timer_coalescing | Removed | undocumented; nothing shows Windows reads it | none found |
| foreground_boost | Removed | 0x26 is short, variable, 3:1: the same as the client default 2 | checked: valleyofdoom's quantum table |
| mmcss_games | Removed | only threads registered to the Games task are affected | checked: [Microsoft MMCSS](https://learn.microsoft.com/windows/win32/procthread/multimedia-class-scheduler-service) |
| system_responsiveness | Kept | 10, never lower: below 10 is clamped to 20 (a test checks) | checked: Microsoft MMCSS |
| mmcss_lazy_mode | Removed | no gain shown; one report of audio artifacts | [djdallmann MMCSS](https://github.com/djdallmann/GamingPCSetup/blob/master/CONTENT/RESEARCH/WINSERVICES/README.md) |
| hags | Kept | wording: on by default on Windows 11 where offered; DLSS Frame Generation needs it. Gate on "offered" not built (see below) | [CD Projekt Red](https://support.cdprojektred.com/en/witcher-3/pc/sp-technical/issue/2278/dlss-frame-generation-how-to-enable-hardware-accelerated-gpu-scheduling) |
| game_mode | Kept | wording: on by default; a two-CCD X3D needs it. Never off in a preset (presets only switch on) | Bitsum guide |
| game_capture | Kept | leaves Game Bar itself alone | — |
| fullscreen_optimizations | Removed | Microsoft measured equal performance to exclusive fullscreen; a global switch breaks Alt-Tab and overlays. A per-game flag is a follow-up | [Microsoft DirectX blog](https://devblogs.microsoft.com/directx/demystifying-full-screen-optimizations/) |
| windowed_optimizations | Kept, gated | Windows 11 22H2 or later (build 22621) | [Microsoft graphics settings](https://devblogs.microsoft.com/directx/navigating-the-redesigned-graphics-settings-page/) |
| mpo | Kept as a fix, never in a preset | note: windowed games lose independent flip; 24H2 and later may ignore `OverlayTestMode` (reports, not verified). `Dwm\OverlayMinFPS` is not used | [NVIDIA KB 5157](https://nvidia.custhelp.com/app/answers/detail/a_id/5157), [Winhance #494](https://github.com/memstechtips/Winhance/issues/494) |
| max_frame_latency | Removed | frame latency is a per-app API (default 3); no trace shows a registry value read | [SetMaximumFrameLatency](https://learn.microsoft.com/windows/win32/api/dxgi/nf-dxgi-idxgidevice1-setmaximumframelatency) |
| flip_queue | Removed | not in the GraphicsDrivers trace; the depth comes from the driver | checked: [djdallmann GraphicsDrivers trace](https://djdallmann.github.io/GamingPCSetup/CONTENT/RESEARCH/FINDINGS/registrykeys_graphicsdrivers.txt), [hardware flip queue](https://learn.microsoft.com/windows-hardware/drivers/display/hardware-flip-queue) |
| dwm_throttling | Removed | not in the DWM trace | checked: [djdallmann DWM trace](https://djdallmann.github.io/GamingPCSetup/CONTENT/RESEARCH/FINDINGS/registrykeys_dwm.txt) |
| memory_compression | Kept, gated | 32 GB of RAM or more | none rigorous |
| page_combining | Kept, gated | 16 GB or more | none |
| sysmain | Kept, gated | 16 GB or more and an SSD system drive | none |
| prefetcher | Removed | launch and boot only, no in-game effect; hurts hard disks | — |
| paging_executive | Removed | pointless with today's RAM; pins memory on small PCs | — |
| large_system_cache | Removed | a file-server policy that favours the file cache over applications | [Microsoft docs](https://learn.microsoft.com/previous-versions/windows/it-pro/windows-server-2012-R2-and-2012/cc785435(v=ws.11)) |
| search_indexer | Kept, never in a preset | breaks or slows Start, Explorer and Outlook search | — |
| background_apps | Kept | Store apps only; note that Windows 11 may not read it | — |
| notifications | Removed | Melvin: it also hides Defender and Windows Security alerts | Melvin, PR #44 |
| auto_maintenance | Removed | Melvin: it stops scheduled scans; also SSD retrim and cleanup | Melvin, PR #44 |
| visual_effects | Removed | `VisualFXSetting` only picks the Performance Options choice; the effects live in `UserPreferencesMask` (binary) and related values, which the restore script can't write back. Low value on a gaming GPU | — |
| print_spooler | Kept, never in a preset | you can't print, not even to PDF | — |
| ntfs_last_access | Kept | now 0x80000003 (disabled, managed by Windows) instead of 0x80000001; the default since 1803 is 0x80000002; read as the raw registry value | [Microsoft IIS blog](https://techcommunity.microsoft.com/blog/iis-support-blog/iis-logs-current-active-logs-timestamp-shows-000000/786821) |
| ntfs_short_names | Removed | no gaming gain; old installers need short names | — |

Removed tweaks stay in `tweaks.RETIRED`: never shown or switched on, but Restore, Restore all
and `restore-tweaks.cmd` still put back a PC that switched one, older captures still name them,
and the queue skips them ("taken out of Frametrace").

Left out, and why:

- **A HAGS "offered" gate.** Whether the GPU and driver offer HAGS needs D3DKMT
  (`KMTQAITYPE_WDDM_2_7_CAPS`); its registry value is missing on the dev PC even though the
  4070 Ti Super offers it, so the registry can't tell. It is the Windows queue's item 6. Writing
  `HwSchMode` where HAGS isn't offered does nothing.
- **Gates the review lists that the code makes moot.** Power settings only ever write the
  plugged-in (AC) value, so "no DC writes" holds already. `timer_global` "on battery" would be
  a gate that changes with the cable; the laptop gate isn't applied to it.
- **The `amd3dvcacheSvc` check for a two-CCD X3D.** The cache layout says the same without
  depending on AMD's driver being installed.
- **A printer check for the Print Spooler.** It stays opt-in and out of presets instead.
- **Making `mpo` build-aware** (`GraphicsDrivers\DisableOverlays` on 24H2+). The reports
  couldn't be checked; the note says so. PresentMon's PresentMode in a capture shows whether
  overlays are in use.

## Additions (2026-12-01, after the safety review)

Melvin's go on the review's new features ("Build both", 17:18). Each restores exactly.

| What | How | Where it shows |
|---|---|---|
| `vrr_optimize` | `VRROptimizeEnable=1;` in `DirectXUserGlobalSettings`: DX11 fullscreen games without VRR of their own get it ([Microsoft](https://devblogs.microsoft.com/directx/os-variable-refresh-rate/)). Does nothing without a G-Sync or FreeSync display; harmless there, so it may go in presets | Graphics |
| `platform_clock` | A fix, not a tweak: deletes `useplatformclock` and `useplatformtick` from `{current}` when an older tool forced them (`BootRemoved`). Restore puts them back as they were; Frametrace never forces them (`off_known=False`), so on a PC where neither is set the row reads "removed" and its switch can't be flipped. Never in a preset | Timers |
| `game_fso@<exe>` | Per game: the `DISABLEDXMAXIMIZEDWINDOWEDMODE` flag in `AppCompatFlags\Layers\<exe>`, what Properties › Compatibility › "Disable fullscreen optimizations" writes (`RegToken`: only this flag; the user's own flags such as `RUNASADMIN` stay). Replaces the retired global switch: Microsoft's data shows no difference for almost every game | Per game |
| `game_gpu@<exe>` | Per game: `GpuPreference=2;` in `UserGpuPreferences\<exe>`, what Settings › Display › Graphics writes. Gated on one GPU (`Machine.gpus`, counted through DXGI like Windows' own list: an integrated GPU counts, Microsoft's software adapter doesn't) | Per game |
| X3D check | Read-only, only on a two-CCD X3D CPU (`tweaks.x3d_check`): the Balanced plan, Game Mode, Xbox Game Bar installed (its package under HKCU's AppModel repository) and AMD's `amd3dvcacheSvc` running. Each line says what to do when it doesn't hold | Above the groups |
| Do Not Disturb | Not switched: Windows 11 keeps its automatic rules in no documented registry value, so Frametrace can't write and restore them exactly. The page says where to set "when playing a game" and opens Settings | In Windows Settings (Windows 11) |

Per-game tweaks are bound to an exe: their id is `game_fso@C:\...\cs2.exe`, so `tweaks.json`,
Restore, Restore all and `restore-tweaks.cmd` put them back without the captures
(`tweaks.find`). The page offers them for the six newest games whose capture recorded the exe
(`game.path`); they never get a queue checkbox (the quick test has no game) and are never in
a preset. A capture records its own game's states as `game_fso` and `game_gpu` in
`system.tweaks` (no path), so runs are named after them ("Fullscreen optimizations (this game)
on → off") and such pairs stay out of baselines.

**Pairs that share one value.** `windowed_optimizations` and `vrr_optimize` both set a pair in
`DirectXUserGlobalSettings`. A `RegPair` still saves the whole string, but Restore now puts back
only its own pair: the saved string exactly when nothing else changed, otherwise the current
string with this pair as it was (and no value at all once it's empty and wasn't there). Either
tweak restores in any order without undoing the other. This settles the open point from #44
(the whole-string restore). `restore-tweaks.cmd` still writes whole strings, newest first, so
the oldest snapshot (the original) is written last.

## Registry reads (Melvin's trace)

The review retired four values on Windows 10-era evidence that Windows never reads them:
`HwFlipQueueLength`, `DXGI\MaxFrameLatency`, `DWM\DisableThrottling`,
`CoalescingTimerInterval`. On the dev PC (26H2):

1. `python tools/registry_reads.py --all --json reads.json` scans System32 and its drivers for
   each name (UTF-16 and ASCII). "nowhere" settles it: nothing in Windows names the value. The
   kernel reads its `Session Manager\kernel` values from the hive at boot, before any driver can
   log it, so for `CoalescingTimerInterval` this is the only evidence. Three controls Windows is
   known to read must be found, or the scan is wrong.
2. Process Monitor, for a name the scan found: a filter "Path ends with" each name, boot
   logging, then CS2 started to its menu and quit. A hit, even NAME NOT FOUND, means Windows
   looks for it.

A value Windows reads comes back from `RETIRED` into the catalog, to be measured with the
quick test and a game.

## Data

`system.tweaks` is shared with the rest of `system` (PRIVACY.md lists it). `quality.judge_pair`
now records the tweaks that differ between two captures (`Pair.tweak_changes`): a pair where
a tweak changed is no longer a baseline or an in-game setting's cost, and a pair where exactly
one tweak changed and no setting did is `usable_for_tweaks`. Captures from before this have no
tweak states and judge as before. Since the additions, a capture also records its own game's
per-game tweaks (`game_fso`, `game_gpu`, no path) in `system.tweaks`.

Finished quick tests are shared too, with sharing on (`share.systest_bundle`, kind `systest`,
consent version 2): the saved record (steps, each run's metrics, each tweak's verdict, drift)
and the PC's `system` as a capture shares it, never a game or a CSV. The window saves the
record in `Documents\Frametrace\system-tests\` and sharing sends every file there;
`python -m frametrace share-preview <file>` shows what goes. The inbox needs migration
`20261201000002_frametrace_systest.sql` and the new `share` function (`server/supabase/README.md`);
the dataset writes them to `systests/<cpu>/<contributor>/<id>.json`. `tools/aggregate.py` turns
them, and the game pairs where one tweak changed, into `docs/tweak-data.md`.

## Not checked on Windows (this PR)

- The real backend beyond CI's read-only checks: switching and restoring each kind on the dev
  PC (registry, a service, a power setting, a hidden plan added and removed, a boot
  setting, MMAgent), elevated and not.
- The elevated helper (UAC prompt, its result file) and the restore script run by hand.
- A boot tweak on a non-English Windows. bcdedit translates its headers and `identifier`, but
  element names (`disabledynamictick`) and `Yes`/`No` stay English, which is
  what `WindowsBackend.boot_get` reads.
- The page at 125% and 150%, and with real Plex.
- A whole queue on the dev PC, restart tweaks included, Restart now and the RunOnce reopen.
- A preset's Apply and Restore (once `PRESETS` has one): one UAC prompt for all its tweaks.
- The hardware gates' probes on the dev PC (`python -c "from frametrace import tweaks;
  print(tweaks.detect())"`: expect `x3d_dual=False, hybrid=False, laptop=False, ram_gb=32.0,
  ssd=True`), and the page reading every tweak as switchable there.
- A standard user approving UAC with a separate administrator's password: an HKCU tweak lands
  in the user's registry, and `tweaks.json` and `restore-tweaks.cmd` in the user's AppData.
- The quick test on the dev PC: run-to-run spread of each metric over five idle runs, and a
  quick queue of a few tweaks, a restart tweak among them (the 90 s settling wait).
- The additions (their own PR): `tweaks.detect()` reporting `gpus=2` on the dev PC (the
  7800X3D's Radeon and the RTX 4070 Ti Super); a per-game fullscreen-optimizations switch,
  checked against the Compatibility tab of cs2.exe's Properties and with a `RUNASADMIN` flag
  already there; a per-game GPU preference, checked in Settings › Display › Graphics;
  `vrr_optimize` with `windowed_optimizations` on, restored in both orders; the Do Not
  Disturb button; a capture's `system.tweaks` carrying `game_fso` and `game_gpu`. The X3D check
  needs a two-CCD X3D PC: its probes (`service_running`, the Game Bar package) run read-only on
  the dev PC with `python -c "from frametrace import tweaks; print(tweaks.probe_x3d())"`.

## Follow-ups

- A line in the general skill on reading the report's `Tweaks:` line (the Skills Bot's lane).
- A per-exe CPU priority for the captured game (IFEO `PerfOptions`), once measured.
- App settings that cost frames while playing, each benchmarked first: Discord (Melvin's
  standing decision), the Steam overlay, a browser's hardware acceleration.
- A ping test, so network tweaks can be measured.
- Not to add, from the safety review: forced HPET or `useplatformtick`, MSI mode or interrupt
  affinity, telemetry or WER services, Storage Sense, Delivery Optimization.
- The registry trace's result ("Registry reads"): a value 26H2 reads comes back from `RETIRED`.
- What Frametrace can measure itself, from the review: `timer_global` through the quick test's
  Sleep(1) with another process holding 0.5 ms; MPO from PresentMon's PresentMode; HAGS and Game
  Mode from 1% and 0.1% lows with a background load (a browser and Discord).
