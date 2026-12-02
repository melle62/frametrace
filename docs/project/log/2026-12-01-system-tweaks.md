# System tweaks: switch, measure and put back Windows settings, with a test queue (#44)

- Why: Melvin's ask (2026-12-01): the system side of tuning, built in, every tweak benchmarked.
  His decisions: no security tweaks, no network tweaks for now, a guided test queue.
- Changed: `frametrace/tweaks.py` (39 tweaks in six groups; exact snapshot and restore of
  registry values, services, power settings, the power plan, boot settings and MMAgent; the
  elevated helper; `restore-tweaks.cmd`; `python -m frametrace tweaks`),
  `frametrace/testqueue.py` (the queue's plan, steps, run checks and fields). Every capture
  records `system.tweaks` (`sysinfo`); runs are named after a tweak's change (`summary`), the
  report lists the tweaks that are on, the System tab shows them; `quality` keeps tweak pairs
  out of baselines and in-game costs. The window: a System tweaks button in the top bar opens
  a page with a switch per tweak, Restore and Restore all, and the test queue (Restart now
  reopens Frametrace through RunOnce). `instruments.Switch` (components.md section 9).
  `tools/window_shots.py` shoots the page and the queue with demo states. Docs: AGENTS.md
  (state, rules, commands, code map, Windows queue), PRIVACY.md, `docs/data.md`, README,
  `docs/project/system-tweaks.md`, the design model (`top_bar`, `tweaks_page`) and
  components.md (section 51).
- Checked: `pytest` 211 pass, 21 skip; with `xvfb-run` on Python 3.12 (Tk) 228 pass, 4 skip;
  `ruff check .` clean. New tests: switch and restore of every change kind against a fake
  Windows, the store written before a change, conflicts, states, the restore script, the
  catalog's rules (no security or network setting), the queue's whole run, and the window's
  page and queue. On CI's Windows: a real HKCU round trip on a test key, and read-only power
  and probe checks. hue's validator passes (0 findings). On Windows: no.
- Review (Claude's PR task, 2026-12-01): a power setting can no longer be switched again on
  another plan than the one it was saved for, an added plan isn't removed while a setting
  saved on it is applied, the queue puts back a tweak Frametrace had already switched by
  switching it again (Restore undid the user's own switch), and the restore script doubles
  `%` in saved values. Tests for each.
- Presets and the queue (Melvin, 2026-12-01 13:31): the test queue is his, shown only with
  `"test_queue": true` in settings.json; users get presets (`tweaks.PRESETS`, `Preset`,
  `preset_switch`, `preset_restore`): several tweaks applied in one go (one UAC prompt) and put
  back in one go, shown above the groups once there are any. Shipped empty: they're filled from
  his queue runs (`docs/project/system-tweaks.md`, "Presets"). Tests for the preset rules, the
  window's Apply and Restore, and the queue hidden by default; `window_shots` shoots demo
  presets and his view (`tweaks-dev`). `pytest` 213 pass, 22 skip; with `xvfb-run` 231 pass,
  4 skip.
- The quick test (Melvin, 2026-12-01 14:00: test tweaks fast, in the software, without a game):
  `frametrace/systest.py` (Sleep(1) with a 1 ms request, high-resolution timer wake-up delay,
  a 240 Hz frame loop's CPU work and start delay; 12 s in its own process;
  `python -m frametrace systest`). The queue's Quick test mode (the default) runs it per step
  unattended, waits 90 s after Windows starts, compares every tweak against the baseline
  (better or worse only when every run beat or lost to every baseline run), flags drift, and
  saves the results to `Documents\Frametrace\system-tests\`. Tests: the metrics against a fake
  clock, the verdict rule, drift, quick mode in the queue and a whole quick queue in the
  window; on CI's Windows a 1 s real test. `pytest` 221 pass, 24 skip; with `xvfb-run` 240
  pass, 5 skip.
- What was tested (Melvin, 14:21): when a queue finishes or is stopped, each finished tweak's
  result stays in `tweak-results.json` and on its row (`Tested 1 Dec · quick test, 5 runs ·
  …`); groups count tested tweaks; a result from other hardware says so; Copy tweaks carries
  them. Benchmark mode takes the baseline page's verdict for the goal. Tests for the store, the
  line and both modes in the window. Sharing quick tests with the dataset is its own PR.
- Second review (Claude's PR task, 2026-12-01 afternoon): a queue step that switches the
  power plan no longer asks the other power tweaks for their start states (the new plan has
  its own values, so the step was stuck on "fix"); restoring a plan the user removed by hand
  activates Balanced instead of failing and blocking Restore all; `restore --all` that fails
  partway reports what it did restore; the quick test notes a coarse timer when Windows has
  no high-resolution one. Tests for the first three. Left for Melvin: with a separate admin
  account, the UAC helper writes HKCU tweaks and `tweaks.json` to that account; and
  `notifications` and `auto_maintenance` also silence Defender alerts and scheduled scans.
- Safety review (Melvin, 15:05: "Do the tweak safety review above", drop `notifications` and
  `auto_maintenance`, fix the separate-admin-account case): each finding checked against its
  source where it could be reached (Microsoft's MMCSS page, valleyofdoom's kernel reads,
  djdallmann's registry traces). 19 tweaks taken out (the review's 17, plus `notifications`
  and `visual_effects`, whose registry value alone changes
  no effect): the catalog is 20. They stay in `tweaks.RETIRED`, restore only, so a PC that
  switched one can still be put back. Hardware gates (`tweaks.GATES`, `Tweak.avoid`,
  `tweaks.detect`: CPU topology, battery, RAM, the system drive's seek penalty, the build): a
  gated tweak reads "not for this PC" with its reason and no switch, the helper refuses it,
  and `preset_switch` never applies a gated or unknown one, nor a `preset=False` fix
  (multiplane overlay, dynamic tick, search indexer, Print Spooler). Corrections:
  `ntfs_last_access` writes 0x80000003; wording for `hags`, `game_mode`, `timer_global`,
  `mpo`, `background_apps`. HKCU tweaks run in the window's process and the helper gets the
  user's store (`--store`), so a separate administrator account no longer takes them. Docs:
  "Safety review" in `docs/project/system-tweaks.md` (every verdict, its gate and source, and
  what was left out), AGENTS.md, the design model and components.md (the gated row). Tests for
  the gates, presets, the topology parser, retired tweaks, the split and `--store`.
  `pytest` 240 pass, 25 skip; with `xvfb-run` on Python 3.12 (Tk) 260 pass, 5 skip; `ruff
  check .`, `sync_skills.py --check` and hue's validator clean. On Windows: no.
- CI fix (2026-12-01): on CI's Windows runner (16 GB of RAM) the gates hid a switch, so the
  page test counted 18 or 19 of 20. Tests now see a desktop no gate stops (`conftest.py`,
  `tweaks.detect`); a Windows-only `real_machine` test reads the real hardware once.
- Open: the list in `docs/project/system-tweaks.md` ("Not checked on Windows"), then the
  follow-ups there.
