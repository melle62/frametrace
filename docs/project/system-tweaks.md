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

## How it works

**The catalog** is `frametrace/tweaks.py` `CATALOG`: 39 tweaks in six groups (Power, Timers,
Scheduling, Graphics, Memory, Background). `python -m frametrace tweaks` lists them with their
state on this PC. Each tweak is a list of changes of six kinds: a registry value (or one
`name=value` pair inside DirectX's settings string), a service's start type, a setting of the
active power plan (through the power API, so hidden settings work), the active power plan
(Ultimate Performance is added when Windows hides it), a boot setting (`bcdedit {current}`) and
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
unused values alone. Undocumented values (`MaxFrameLatency`, `HwFlipQueueLength`,
`CoalescingTimerInterval`, `NoLazyMode`, DWM throttling, the fullscreen-optimization flags) are
in the catalog marked UNDOCUMENTED: measuring them is the point.

**State.** Each tweak reads as on, off (Windows' default), custom (neither), unknown (Windows
won't say: `bcdedit` and `Get-MMAgent` need administrator rights, so without them a boot or
memory tweak reads unknown unless Frametrace switched it), pending (changed since Windows
started and needs a restart) or n/a (the service or power setting isn't on this PC).

**Switch and restore.** The first time Frametrace touches a tweak it saves the exact state of
every setting the tweak changes (the value and its type, or that there was none, and whether
the registry key existed) in `%APPDATA%\Frametrace\tweaks.json`, written before Windows is
changed. Restore writes that back, never an assumed default; a plan Frametrace added is
removed. A tweak that was on before Frametrace saw it switches to Windows' default (off) only
when that default is known. Two tweaks that change the same setting (the two power plans)
can't both be applied. A power setting is saved for the plan that was active when Frametrace first
switched it: while it is applied, Frametrace won't switch it again on another plan (a plan no
one saved), and Restore won't remove a plan Frametrace added while a setting saved on that
plan is still applied (`tweaks.plan_moved`, `tweaks.plan_users`). Next to `tweaks.json`, `restore-tweaks.cmd` holds every saved value as
a `reg`/`sc`/`powercfg`/`bcdedit`/PowerShell line, for a PC where Frametrace won't start; on its
next start Frametrace notices restored settings and forgets them (`tweaks.reconcile`).

**Administrator rights.** HKLM values, services, the power plan, boot and memory settings need
them; HKCU values (Game Mode, notifications, background recording) don't. When the window
isn't elevated, a switch runs `python -m frametrace tweaks on|off|restore ID` as administrator
(one UAC prompt each) and reads its result from `tweaks-result.json`. The queue panel offers
Run as administrator to answer once.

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
4. Later, community data (`usable_for_tweaks` pairs) confirms or corrects them across PCs.

## The test queue (`frametrace/testqueue.py`)

Melvin's tool for measuring tweaks, behind the `test_queue` setting.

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

## Data

`system.tweaks` is shared with the rest of `system` (PRIVACY.md lists it). `quality.judge_pair`
now records the tweaks that differ between two captures (`Pair.tweak_changes`): a pair where
a tweak changed is no longer a baseline or an in-game setting's cost, and a pair where exactly
one tweak changed and no setting did is `usable_for_tweaks`. Captures from before this have no
tweak states and judge as before.

## Not checked on Windows (this PR)

- The real backend beyond CI's read-only checks: switching and restoring each kind on the dev
  PC (registry, a service, a power setting, the Ultimate plan added and removed, a boot
  setting, MMAgent), elevated and not.
- The elevated helper (UAC prompt, its result file) and the restore script run by hand.
- A boot tweak on a non-English Windows. bcdedit translates its headers and `identifier`, but
  element names (`disabledynamictick`, `tscsyncpolicy`) and `Yes`/`No` stay English, which is
  what `WindowsBackend.boot_get` reads.
- The page at 125% and 150%, and with real Plex.
- A whole queue on the dev PC, restart tweaks included, Restart now and the RunOnce reopen.
- A preset's Apply and Restore (once `PRESETS` has one): one UAC prompt for all its tweaks.

## Follow-ups

- A community table of tweak costs from `usable_for_tweaks` pairs (`tools/aggregate.py`), and a
  line in the general skill on reading the report's `Tweaks:` line (the Skills Bot's lane).
- Per-exe tweaks for the captured game: its CPU priority (IFEO `PerfOptions`) and its
  fullscreen-optimizations flag.
- App settings that cost frames while playing, each benchmarked first: Discord (Melvin's
  standing decision), the Steam overlay, a browser's hardware acceleration.
- A ping test, so network tweaks can be measured.
