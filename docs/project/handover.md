# Frametrace: handover

The long-lived state of the project, for any AI picking it up. AGENTS.md has the rules; this
doc has the state, the decisions and why. Every PR adds an entry to `docs/project/log/`;
Claude's daily report work folds merged entries into this doc. Moved here from the claude.ai
Project on 2026-11-29 (the Project syncs the repo, so this copy is the one it reads).

**Status (2026-12-05):** alpha. `main` = PR #67 (`63a5f26`). Open: PR #65 and #68 (community
data 2026-12-04 and 2026-12-05), PR #66 and #69 (the 2026-12-04 and 2026-12-05 reports; #69
builds on #66). `pytest` on Linux (no Tk): 299 pass, 43 skip. CI on Python 3.10 and 3.13.
Dataset `data` `91c1070` (2026-12-05 02:26 UTC): 436 captures, 37 comparisons, 16 usable
one-change pairs (CS2, Dust Benchmark). CS2 build 27045800. The Auto CS2 Benchmark runs on
"Frametrace Mirage" v1, v2 and v3 don't count yet: every pair fails "both clean" (v3's
overnight long run, Base `20261203-221518-cs2`: 275 of 275; runs 1.00-1.81% hitch time,
mostly in smoke_stack and close_quarters; the Base drifted 0.7% over 6.5 h). A second scene
can count: Angel's "de_dust2 (3240880604, 2026-02-01)" Base bundle `20261204-180018-cs2`
(3 runs, about 909 FPS) has 0.05-0.07% hitch time. "FPSFreq 1" (`20261204-072542-cs2`) on
that tag ran 819.6 FPS with the same settings; its label names another map.

## Docs

| Doc | What |
|---|---|
| `docs/project/ai-team.md` | who does what, Claude's PR task, schedules, loop tests |
| `docs/project/improvement-report.md` | the Research Bot's daily report and its prompt |
| `docs/project/trial-runs.md` | how Melvin benchmarks so pairs count |
| `docs/project/fh6-config.md` | FH6's settings file, for the ForzaTech reader |
| `docs/project/system-tweaks.md` | system tweaks: Melvin's decisions, the catalog's rules, restore, the test queue |
| `docs/project/audits/design-audit.md` | the five-stage design audit: 108 findings, their fixes, Melvin's 17 decisions, the Windows checks (evidence in `audits/shots/`) |
| `docs/project/log/` | one entry per PR |
| `docs/reports/` | the daily improvement reports |
| `docs/data.md`, `docs/presentmon.md` | data pipeline; PresentMon findings and thresholds |
| `bots/` | each AI's standing instructions |

Records of finished work stay in the claude.ai Project as history (not updated): captures feed
(PR #8, #11, #13), benchmark tags and multi-select (PR #17, #18), data collection (PR #6) and
its revision (PR #19, #20, frametrace-data #1, PR #22), the Cursor trial, the AGENTS.md draft,
the old review-task prompt (v1-v3).

## What it is

An open-source, lightweight game benchmark for Windows that tells you **which in-game settings
to change** for a goal you pick. The loop:

1. Pick a goal: higher average FPS, higher 1% lows, lower latency, less stutter, or a target FPS
   at the best quality.
2. Benchmark a repeatable scene (hotkey, PresentMon).
3. Frametrace names the game, reads its graphics settings where it can, and writes one report
   that is a **ready-made prompt** for any AI.
4. The AI answers in one short block: 1-3 in-game changes, tried one per run.
5. Change one, capture again, compare: better for the goal or not (outside run-to-run noise),
   and the next step.

The idea came from a real CPU upgrade (Ryzen 7 7700 → 7800X3D): comparing CS2 before and after,
and spotting a RAM speed problem (EXPO off), took a lot of manual work.

## Direction and Melvin's decisions

- **Not a bottleneck finder** (corrected 2026-11-26). The bottleneck split is evidence that
  tells the AI which kind of setting can move the frame rate, not the headline.
- **Current settings:** read config files per engine, fall back to asking the user (paste or
  screenshot). **Goals:** all five. **Delivery:** copy-paste prompt; built-in API calls maybe
  later as Pro.
- **Skills:** a game skill per tested game, plus one general skill that runs a game study
  before a game gets its skill (DayZ, FH6 next).
- **Data:** "collect all data available and then aggregate the high quality contributors…
  All data we collect is valuable." Opt-in upload to a Supabase inbox, public export to
  `melle62/frametrace-data`; consent asked once; privacy contact = GitHub issues.
- **Answers:** a short text block (what to change, what happened vs the last run), in
  Frametrace's instrument voice.
- **Simple:** the UI stays "elegantly simple". The goal stays out of the captures rail.
- **Runs don't auto-group:** Melvin bundles runs himself.
- **Skills change only through a PR Melvin merges.** Measured numbers come from
  `tools/aggregate.py` or runs he names; research goes in tagged "guide" with a link.
- **CS2 stances:** never suggest Dynamic Shadows "Sun Only" or Global Shadow Quality "Low"
  (Medium is the lowest); keep Boost Player Contrast on.
- **Discord:** users keep it running, so recommend Discord settings that cut its cost, each
  benchmarked first. Hardware Acceleration off is the recommendation for now.
- **PRs (2026-11-29):** every PR from Claude or a Grok Bot ends "ready for Melvin" with docs
  up to date; smaller improvements are done in the loop, not left for him; the daily
  improvement report lands as a PR that Claude works. See `docs/project/ai-team.md`.
- **Baselines (2026-11-30, PR #28):** a tuning session is measured against a baseline the user
  picks, as a layer in the captures tree; clicking it opens the whole session on one page.
- **Scope (2026-11-30, PR #31):** FPS on top of frame time, each on its own round scale.
- **Design (2026-11-30, PR #33):** yellow only for the trace and its swatches, the primary
  button, focus and the selected row's edge; the bottleneck split bar is the squint test's one
  named exception; Compare's legend is a plain key. Everything else the window ships today is
  written into the design model (`platforms.tk`), and `tests/test_design_model.py` keeps
  `theme.py` equal to it.

## What's built

- **Window** (`python -m frametrace` or `Frametrace.bat`): top bar (status lamp, Start capture,
  Dark / Light); a rail with RECORDING (Benchmark tag field first, folds) and the captures list
  as a tree (headings → baselines → runs and bundles → a bundle's runs), drag to bundle, move
  or bind to a baseline, Ctrl+click multi-select with Delete / Ctrl+G / Esc; tabs Summary,
  Report, Game, System, Compare; the Summary as one column (verdict and split bar, readouts,
  runs, the FPS-over-frame-time scope, checks); the goal in the action row next to Copy; a game
  profile page and a baseline page. Every control takes keyboard focus; the window follows
  Windows' display scale and stays inside the work area. Checked on the dev PC at 100%, 125%
  and 150% with real Plex (design audit stage 5).
- **Analysis:** average, 1% / 0.1% lows (present-to-present and CPU-side), worst second,
  per-second FPS, hitches, GPU/CPU/waiting split, cap detection, present mode, VSync, tearing,
  PC latency (Reflex markers).
- **Game identification:** Steam manifest, else exe version resource, else window title; engine
  from shipped files. **Settings readers** per engine: Source 2 (checked on CS2), Unreal and
  Unity (unverified on real installs). Privacy filter drops IDs, paths, e-mail.
- **System info:** CPU, GPU and driver, RAM speed vs kit, board and BIOS, OS, displays, power
  plan, Game Mode, HAGS, memory integrity.
- **Sharing:** opt-in, scrubbed `result.json` + the game's CSV rows; bundles and benchmark tags
  included; `share-preview` CLI. Inbox: Supabase project `frametrace` (ref
  `hompvqrkzyoeljcrastw`, eu-north-1). Export daily 02:23 UTC to the `data` branch, started
  by the inbox's pg_cron (GitHub's 04:17 schedule is a fallback); when it has published, the
  inbox wakes Ari's chain and starts the aggregate, which opens a PR with the community tables.
  Details: `docs/data.md`.
- **Skills:** `skills/frametrace` (general, game studies, shared rules, answer templates) and
  `skills/frametrace-cs2` (tested on one PC, build 26879581). Every report ends with a `Skill:`
  link to the live SKILL.md. Account copies in Melvin's Claude account don't follow the repo:
  refresh them after a skill PR merges.
- **Saved captures:** `Documents\Frametrace\captures\<date>-<game>\` (raw CSV, `result.json`,
  `report.md`, `trace.json`). CLI: `report`, `compare`, `inspect`, `share-preview`. The rail
  lists runs saved by another process as they land (PR #53).
- **Contributor ID** (PR #45): the rail's foot shows each install its key, SHA-256 of its
  install ID, computed alike by the app and the inbox; a click opens its page in the dataset.
  Old salted keys move to the new ones on an install's next share.
- **System tweaks** (PR #44, #47; `docs/project/system-tweaks.md`): 22 Windows settings with
  a switch each and exact restore, hardware gates, per-game tweaks, the X3D check, presets
  (shipped empty) and Melvin's test queue with the 12 s quick system test. Every capture
  records every tweak's state. Sharing quick tests (PR #46) waits on Melvin deploying its
  migration and `share` function.
- **Extensions** (PR #49-#56; `docs/extensions.md`): add-ons in their own repos drive
  Frametrace through `frametrace/extension.py` (Steam launch, logs, config edits with
  crash-safe restore, marked recordings cut to sections on PresentMon's clock, the game's own
  report). Run from a game's profile page with options and flags, or `python -m frametrace ext`;
  installed from the Market (official index in `melle62/frametrace-market`, hash-checked, or a
  GitHub address). First: Auto CS2 Benchmark (`melle62/frametrace-cs2-auto`, private for now).

## Key numbers and rules

- Compare noise bands (two identical CS2 runs): average and median 1%, lows and P99 3%, 0.1%
  low and worst second 5%, max frame time 15%, hitch time 0.2 pp, PC latency 3% / 5%, seconds
  at target 3 pp.
- GPU-limited: GPU busy ≥ 90% of the frame. Hitch: ≥ 2× the median of 30 neighbours each side
  and ≥ 4 ms longer. Capped: GPU headroom and per-second FPS pinned. No CPU ceiling.
- A pair counts as a setting's cost only if `tools/aggregate.py` finds it usable: same system,
  display, benchmark tag, settings read on both, clean runs, exactly one setting changed.

## Findings on the dev PC

- **CS2 validation** (benchmark map): CPU-side 1% low within 1-1.5% of VProf; repeatable
  (r 0.996); GPU-limited 97.6%; Frametrace costs nothing measurable. Reflex Off / On / On +
  Boost: PC latency median 7.25 / 6.83 / 6.30 ms, FPS 430 / 427 / 414.
- **Discord's Hardware Acceleration** caused the clean/hitchy split (1% low 229 FPS with
  Discord quit, 155 on defaults with hitches ~105 ms apart, 214 with it off).
- **Measured community pairs** (Dust Benchmark, RTX 4070 Ti SUPER, 1 person; CS2 renders
  1920×1440 stretched on the 2560×1440 display, which the tables name; the
  2026-11-30 aggregation, in the CS2 skill since PR #32), average FPS: MSAA 2X → 4X −4.9%;
  `videocfg_particle_detail` 0 → 2 −2.5% (CPU-side 1% low −10.2%); `videocfg_ao_detail`
  0 → 3 −2.1% (2 runs); High Dynamic Range Quality → Performance +3.0%; Global Shadow Quality
  Low → Medium −3.3%, Medium → Low +3.2%, Medium → High −3.4%, High → Medium +3.5%.
- **Combined change** (2026-11-26): Particle High → Low, MSAA 4X → 2X, AO → Disabled together
  cut GPU busy 12%; since 2026-11-30 each one is measured alone (above).
- **Grok Bot window** draws ~224 frames/s: close it while benchmarking.
- **Anubis Deathmatch** (2026-11-26): every run after Base ~30% lower on 1% lows from hitches
  on a ~105 ms rhythm, likely Discord; live play spreads wider than the benchmark map.

## Technical notes and risks

- PresentMon 2.6.0 console, three CSV schemas (trust the header, not Intel's README); needs
  admin or "Performance Log Users". Debloated Windows: HTTPS falls back to `curl.exe`.
- Anti-cheat: CS2 (VAC) works; DayZ (BattlEye) unverified.
- HAGS can overstate GPU busy (its registry value is missing on the dev PC); DLSS Frame
  Generation frames aren't labelled.
- Cloud sessions: attach `melle62/frametrace` with push through add_repo; GraphQL is blocked,
  use REST; workflow dispatch through the API is refused (403). A Claude session can't edit a
  scheduled task Melvin created, so task prompts point at files in `bots/`.
- Claude on the dev PC (computer use): terminals are click-only, so Melvin runs commands;
  PowerShell blocks `.venv\Scripts\activate` (call `.venv\Scripts\python.exe`); screenshots shift
  colours on the HDR OLED, so colours are judged from `tools/window_shots.py` images.
- Tk on Windows draws no highlight ring on a label: a focus ring belongs to a frame.
- GitHub schedules can run hours late (the export on 2026-11-27 and 2026-11-29).

## Open questions

- Which AIs handle the prompt and answer block best? Does a pasted skill help non-Claude AIs?
- Typing or pasting settings for games without a reader?
- An app check for other apps drawing frames and steady-interval hitches (AGENTS.md
  section 11)?
- ~~How to make the export reliably precede the 06:10 digest?~~ Since 2026-11-30 the inbox
  starts the export at 02:23 UTC and the export wakes Ari's chain (`docs/data.md`, "The daily
  release"); the report's 19:23 UTC cron isn't needed.

## Next steps

1. The CS2 skill's Measured costs prose cites export `fec4eaf` and the 16 usable Dust
   Benchmark one-change pairs (PR #42, merged). Still unmeasured: Global Shadow Quality → Very
   High, Model / Texture Detail (every Dust Benchmark run has it Low), one Trilinear run, and
   FSR. MSAA 2X → None and CMAA2 from None are measured (the two-key 2X → CMAA2 path is not a
   counted pair); Shader Low → High and Texture Filtering 16X → 4X are measured. Same-settings
   Base bundles of two sessions on 2026-11-30 differ by about 7%: compare only within one
   session. "Frametrace Mirage v2" bundles agree within about 1.5% across one evening, but
   its runs have 1.03-1.41% hitch time, over the 1% clean bar, so no v2 pair counts yet
   (2026-12-03 report, Outcome). The map is version 3 since 2026-12-03 (a shorter start);
   v3's runs aren't clean either: its smoke_stack and close_quarters sections hold 1.5-3.4%
   hitch time each (2026-12-04 report). Counted costs come from Dust Benchmark until then,
   and from Angel's de_dust2 workshop map (3240880604), whose Base is clean (2026-12-05
   report).
2. Windows checks by hand of PR #11, #13, #17, #18, #19 and #28 (lists in AGENTS.md section 2:
   dragging with a real mouse, multi-select, benchmark tags); light mode by Melvin's own eye.
3. The ForzaTech settings reader for FH6, then FH6 one-change runs.
4. Game studies: DayZ (BattlEye, no built-in benchmark) and FH6.
5. An Unreal and a Unity game on the dev PC to check those readers.
6. Package as an `.exe` (PyInstaller) with PresentMon, its notices, fonts and icon.

## Latest changes

Folded in from `docs/project/log/` (newest first):

- 2026-12-05: PR #69 (this report's PR, built on #66): `bots/research.md` rule 10 compares a
  long run's test bundles with the Base blocks on either side and gives the blocks' spread,
  and flags a run whose label names another map than its tag. The Outcome: TODAY moves to
  de_dust2 (Texture Low → High), the first clean scene outside Dust Benchmark.
- 2026-12-04: PR #67 (merged): a manifest `choice` with `add` is a list the user adds to
  (Add, Remove, `add_choice(look, arg, text)`, kept in `settings.json` `ext_choices`); a label
  already in the list is refused. Auto CS2 Benchmark 0.6.0 uses it for any Workshop map.
  Open: Add, the dialog and Remove on the dev PC.
- 2026-12-04: PR #66 (the 2026-12-04 report): `bots/research.md` rule 10 names the sections that
  hold a benchmark's hitch time when its pairs all fail "both clean", and writes a resolution
  only as both values read from one run. The Outcome: Mirage v3 can't give a measured cost
  until smoke_stack and close_quarters hitch less, or the clean check leaves them out (your
  go); TODAY runs on Dust.
- 2026-12-03: PR #64 (merged): Windows doesn't sleep or turn the display off while an
  extension runs (`process.keep_awake`). Open: a plan longer than the sleep timer on the dev PC.
- 2026-12-03: PR #63 (merged): an extension's options as a planner: groups, tables, `multi`
  values, and a `preview(look, argv)` of the plan beside Start. Open: the panel on the dev PC.
- 2026-12-03: PR #60 (merged): `bots/research.md` rule 10 says when a benchmark's
  pairs all fail "both clean" (Mirage v2), lists background runs and whether their bundle left
  them out, reads a vanished contributor key as PR #45's new key, and never reads a Base's
  settings from a run that recorded the Workshop Tools' config. The report's Outcome corrects
  the Mirage Base: Model / Texture Detail and Shader Detail Low, so tests run Low → High.
- 2026-12-03: PR #59 (merged): the CS2 skill: Model / Texture Detail runs Low → High on Dust
  (seen 0 = Low), Shader Detail's cost is "1 run".
- 2026-12-03: PR #61 (merged): Claude's PR task works a new Claude PR on its next run.
- 2026-12-03: PR #62 (merged): the Source 2 reader skips files with "tools" or "default" in
  the name. Every dev-PC CS2 run of 2026-12-02, and of 2026-12-03 before it, recorded the
  Workshop Tools' `cs2_video_tools.txt` (MSAA 4X, Shadows High, Texture Detail High) while the
  game ran `cs2_video.txt` (None, Medium, Low). Open: Melvin decides whether to repair those
  runs' `game_settings`, local and shared.
- 2026-12-02: PR #57 (merged): `Host.focus()`: an extension brings its game's window to the
  front (Auto CS2 Benchmark 0.4.1 does it at every launch).
- 2026-12-02: PR #56 (merged): an extension's flags as a grid of checkboxes under its options
  row, grouped. Open: the panel on the dev PC at 100%, 125%, 150%.
- 2026-12-02: PR #55 (merged): the Market (`frametrace/market.py`): official extensions from
  `melle62/frametrace-market`'s index, hash-checked; custom ones from a GitHub address after a
  warning. Open: frametrace-cs2-auto is private, so the Market can't install it yet.
- 2026-12-02: PR #54 (merged): run an extension from its game's profile page (options,
  Start, its lines, Stop).
- 2026-12-02: PR #53 (merged): the rail lists runs saved outside the window every 2 s;
  `report.md` lists a marked run's sections.
- 2026-12-02: PR #52 (merged): `Recorder.halt()` stops PresentMon and analyses later; an
  extension can pass the game's own report (`result.json` `game_report`).
- 2026-12-02: PR #51 (merged): `Host.foreground()`, after a 40.6 FPS run with CS2 in the
  background (`20261202-165718-cs2`).
- 2026-12-02: PR #50 (merged): Windows command output read with `errors="replace"` (tasklist's
  0xFF digit grouping broke the extension on the dev PC).
- 2026-12-02: PR #49 (merged): the extension API and loader, marked recordings cut to the
  extension's window on PresentMon's clock (`clock.py`). Open: a marked recording on real
  PresentMon, the first Workshop-map runs.
- 2026-12-02: PR #48 (merged, the 2026-12-02 report): `bots/research.md` reads the previous
  report as Claude worked it and carries its Outcome over.
- 2026-12-01: PR #46 (merged): quick system tests shared as kind `systest` (consent version
  2), `docs/tweak-data.md` from `tools/aggregate.py`. Open: Melvin applies the migration and
  deploys `share`, and merges the frametrace-data PR.
- 2026-12-01: PR #47 (merged): per-game tweaks, VRR, the platform clock fix, a GPU count gate
  and the X3D check. Open: Melvin's registry trace.
- 2026-12-01: PR #44 (merged): system tweaks, exact restore, gates after the safety review
  (19 taken out), presets and the test queue. Open: the "Not checked on Windows" list in
  `docs/project/system-tweaks.md`.
- 2026-12-01: PR #45 (merged): the Contributor ID in the rail; keys computed from the install.
  Open: the dev PC check of the row.
- 2026-12-01: PR #42 (merged): the CS2 skill's MSAA None, CMAA2, Shader and Texture Filtering
  costs (export `fec4eaf`).

- 2026-12-01: PR #43 (this report's PR): `tools/aggregate.py --report` lists the counted
  pairs with both sides' capture IDs; `bots/skills.md` cites a measured cost only with them,
  `bots/research.md` names which session's pairs count. PR #42 had cited bundles the tables
  don't count.
- 2026-12-01: PR #41 (merged), community data on `fec4eaf`: MSAA 2X → None, None → CMAA2,
  Shader Detail Low → High, Texture Filtering 16X → 4X; 16 pairs in all.
- 2026-11-30: PR #40 (merged): the community tables name the game's resolution on the display
  (`1920×1440 on 2560×1440`), read per engine by `gamesettings.resolution()`.
- 2026-11-30: PR #39 (merged): a new bundle with no label is saved with its one change as
  `user.label` (`feed.auto_label`). Open: a look on the dev PC.
- 2026-11-30: PR #38 (merged): Compare warns when A and B are two games or two benchmarks, and
  such a pair isn't shared as a comparison (`summary.same_scene()`). Open: a look on the dev PC.
- 2026-11-30: PR #36 (merged): the CS2 skill's Measured costs prose cites export `dc72777`
  (MSAA, Particle, AO and shadow pairs).
- 2026-11-30: PR #37 (merged): `bots/research.md` saves a second report the same
  day as `-improve-2.md` (the evening report would have overwritten the morning one) and has
  the digest name the changed setting of unlabelled bundles.
- 2026-11-30: PR #35 (merged): the inbox's pg_cron starts the export at 02:23 UTC (GitHub ran
  its schedules 8-11 h late) and the export's `done` wakes Ari's chain and the aggregate PR
  (`docs/data.md`, "The daily release"). Open: Ari moving the Bots' routines into the chain;
  the GitHub token in Vault expires about 2027-11-30.
- 2026-11-30: PR #34 (merged): README, handover and AGENTS.md brought up to date after the
  design audit.

- 2026-11-30: PR #33 (merged), the five-stage design audit: 108 findings; the P1s, P2s and
  docs-line P3s fixed model first (contrast to WCAG AA, every padding on the spacing scale,
  hotkeys in Plex Mono, keyboard focus, narrow layouts, the work area, the dialog's position);
  Melvin's 17 decisions applied (A, O, Q option 1; the rest as the window ships);
  `tests/test_design_model.py`; README images retaken in Plex; checked on the dev PC at 100%,
  125% and 150%, where two focus failures were found and fixed.
- 2026-11-30: PR #32 (merged), community data: five new CS2 one-change pairs (AO, MSAA,
  Particle, shadows Medium ↔ High), eight in all.
- 2026-11-30: PR #31 (merged): the scope's FPS screen above frame time, each on its own round
  scale; each pane fits only the channels that are on; label contrast (`text4` off readable
  labels).
- 2026-11-30: PR #29 (merged): the CS2 skill cites export `929dcc4`; community-data rows are
  measured costs, not advice.
- 2026-11-30: PR #28 (merged): baselines in the captures tree (bound rows named after and
  measured against their baseline), the baseline page, and the Summary as one column.

- 2026-11-30: PR #30 (this report's PR): `bots/claude.md` no longer counts a Claude
  session's unprefixed comment (it ends with the Claude Code footer) as Melvin's, and
  re-fetches comments right before a "Claude work ·" comment (PR #28 got a third "ready"
  that changed nothing; PR #29 two reviews 7 s apart). `bots/research.md`: the digest always
  writes its file, and every run's DATA line carries EXPORT LATE. `fh6-config.md`: a reader
  must not miss Store installs.
- 2026-11-30: PR #27 (merged): time left shows only in the top bar while recording (the
  summary box's bar and the scope sweep are gone). Open: a look on Windows, dark and light.
- 2026-11-29: PR #26 (merged), the second report PR: the FRESHNESS addition and raw READ FIRST link in
  `bots/research.md` (Melvin's PR #25 comment), the aggregate called daily in
  `bots/skills.md`, the report's recorded prompt brought to v2. From Melvin's PR #26 comment:
  the Skills Bot now reads merged reports' Outcome and takes its "Ready" lines;
  `bots/claude.md` writes those lines self-contained; PR #25's Outcome rewritten that way.
- 2026-11-29: PR #25 (merged), the first report PR: sharing no longer notes a run compared
  with itself. PR #24 (merged): the Bots' `research.md` and `skills.md` copied into `bots/`.
- 2026-11-29: PR #23 (merged), docs, bot rules and improvement reports moved into the repo;
  one Claude task for all PR kinds (`bots/claude.md`).
- 2026-11-29: PR #22, community tables daily (04:53 UTC); first CS2 community table.
- 2026-11-28: PR #21 (measured HDR and shadow pairs), PR #20 (tests never share), PR #19 (bundles
  and benchmark tags in sharing and aggregation).
