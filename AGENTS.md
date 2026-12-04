# AGENTS.md: Frametrace for AI agents

Read this before you change anything. Grok Build and other coding agents load this file on
their own. Grok Bot: read it from
`https://raw.githubusercontent.com/melle62/frametrace/main/AGENTS.md`.

Frametrace is built by one person, Melvin (GitHub `melle62`), working with two AIs: Claude and
Grok Bot. Section 9 says who does what. Melvin decides and merges; you propose.

## 1. What Frametrace is

An open-source, lightweight game benchmark for Windows that tells you **which in-game settings
to change** for a goal you pick. It is a tuning tool, not a bottleneck finder.

1. Pick a goal: higher average FPS, higher 1% lows, lower latency, less stutter, or a target
   FPS at the best quality (`goals.py`: `avg_fps`, `lows`, `latency`, `stutter`, `target`).
2. Benchmark a repeatable scene with a hotkey (Intel PresentMon records every frame).
3. Frametrace names the game, reads its current graphics settings where it can, and writes one
   report that is a **ready-made AI prompt**: goal, task, numbers, game, settings, evidence.
4. The user pastes it into any AI and gets one short answer block: 1-3 changes, one per run.
5. Change one setting, capture the same scene again, compare. The comparison says whether B is
   better for the goal (outside run-to-run noise) and asks the AI for the next step.

Stack: Python, **stdlib only** (the tkinter window, sharing and Windows APIs included),
wrapping the PresentMon console 2.6.0. MIT. Alpha.

## 2. Current state (2026-11-30)

- `main` has PR #58 (merged 2026-12-03). `pytest` on Linux: 290 pass, 40 skip (Tk and
  Windows-only, 2026-12-03); with a display (`xvfb-run`, Python with Tk) 180 pass, 1 skip
  (PR #38); on the dev PC's Python 3.15 177 pass, 1 skip (before PR #36).
- The captures list (`feed.py`): one row per run, named after what changed from the row
  before, measured against a base; each game has a profile page. Checked on Windows by Cursor
  (2026-11-27, PR #8): the right-click menus and the real CS2 list (no separate `CS2.EXE`
  heading). 125% and 150% seen through `tools/window_shots.py` on the dev PC (2026-11-30).
- Since PR #11, runs don't stack on their own: the user drags a run onto another to bundle
  repeats (`user.bundle` in `result.json`), a bundle opens as a tree of its runs, and rows drag
  out of bundles and between groups. A bundle made without a label is saved with the one change
  it is named after as its `user.label` (`feed.auto_label`), so the name travels with its runs
  and the shared data; it still reads as a change while it matches. Not checked on Windows yet:
  dragging with a real mouse (the tree at 125% and 150% seen in `tools/window_shots.py`,
  2026-11-30).
- Since PR #13, the rail reads as a tree (heading → runs and bundles → a bundle's runs), the
  goal sits in the action row next to Copy instead of the rail, RECORDING folds, names wrap,
  and the rail's width drags (280-640 px). Seen in `tools/window_shots.py` at 100%, 125% and
  150% (2026-11-30): guide lines, chevrons, two- and three-line rows. Not checked by hand yet:
  clicking a bundle's chevron, the goal controls at narrow widths, dragging the rail's edge.
- Benchmark tags (`user.benchmark` in `result.json`): the rail's Benchmark field tags the next
  captures with the scene ("Mirage Benchmark"); its list holds every tag captures already have,
  and right-click › Benchmark retags runs. Each tag gets its own base, and a row is named after
  the change from the run of the same benchmark before it. Since PR #38, Compare warns when A
  and B are two games or two benchmarks, and such a pair isn't shared as a comparison
  (`summary.same_scene()`). Not checked on Windows yet.
- Multiple selection: Ctrl+click selects any number of rows; Delete, Ctrl+G (group),
  right-click (bundle, benchmark, move, delete) and dragging act on all of them; Esc clears.
  Not checked on Windows yet.
- Baselines (`user.baseline` in `result.json`, the folder name of one of the baseline's runs):
  right-click › Make baseline turns a run or bundle into a layer of the rail's tree (heading →
  baseline → run or bundle → a bundle's runs), shown as a recessed well with a REF swatch and
  guide. Rows dropped on its header are bound to it: named after the change from the baseline,
  measured against it, and one selected bound row compares against it with no second click
  (`App.compare_keys`). A click on a baseline's header opens its page (`App.render_layer`,
  `feed.layer_summary`): every bound row against the baseline, best first for the goal, with
  what each changed; its menu can bind the rest of the heading (a session group) in one go. Logic in `feed.bind_layers`; the window keeps a layer bound when the
  run it's named after leaves (`App._repoint`). `tools/aggregate.py` pairs each bound row with
  its baseline. The well, guides and baseline page seen in `tools/window_shots.py` at 100%,
  125% and 150% (2026-11-30); not checked by hand yet: dragging onto a baseline's header with a
  real mouse.
- A design audit of the window on the dev PC (2026-11-30, Claude through the desktop app, at
  100% and 1440p) fixed: disabled menu entries that looked clickable, the benchmark field's
  stuck selection highlight, hitch markers hatching a hitchy run's trace, Compare's bars and
  chips at narrow widths, the report's line length, the tab hint and split legend clipping, and
  the baseline page's table below 720 px. Light mode and 125%/150% were checked with real Plex
  in stage 5 of the design audit (below); light mode by eye is still Melvin's.
- The five-stage design audit (`docs/project/audits/design-audit.md`, 2026-11-30): stages 1-4
  recorded 108 findings; stage 5 fixed the P1s and P2s and the P3s that are docs lines, model
  first. Melvin decided its 17 open questions on PR #33 (its "Melvin's decisions, applied"):
  yellow is only the trace and its swatches, the primary button, focus and the selected row's
  edge; the model records the window's shipped sizes, strokes, focus ring and labels
  (`platforms.tk`); `tests/test_design_model.py` keeps `theme.py`'s colours, spacing and top
  bar equal to the model. New rules from it: `text4` is for disabled controls and separators
  only; `text3` reads `text2` on `surface2`; form controls
  draw `border_control`; the primary button's hover and press are `trace_hover` and
  `trace_pressed` (yellow in both modes); padding and gaps read `theme.sp()` steps, and the
  window's control sizes sit in `theme.CONTROL`. Narrow layouts give way in order
  (`PanelHead`, Compare's delta grid, the capture header). Checked on the dev PC (2026-11-30,
  100%, 125% and 150%, real Plex): every view in both modes, the work area at 150%, the
  dialog's position, the hotkey error, keyboard focus; two focus failures found there were
  fixed (Tk on Windows draws no ring on a label, so tabs ring a frame; the primary button's
  ring is `text1`). README images retaken in Plex.
- The scope is a split screen since 2026-11-30 (Melvin's ask): FPS on top, frame time under
  it, one time axis, each pane on its own round scale (`instruments.nice_fps_div`:
  `200 FPS/div · 1 ms/div · …`). The FPS line is each trace bucket's frames over the time
  they took (`trace.json` format 2 adds `fps`; a format-1 trace is rebuilt from its CSV, or
  without one its FPS comes from 1000 / median). An `FPS` chip hides the pane; Compare draws
  REF A under B in both panes. Each pane fits only the channels that are on (CH1 hidden: GPU
  and CPU busy fill the frame-time pane). Checked on the dev PC (2026-11-30, Claude through
  the desktop app, 100%, 1440p, real Plex): both panes and their labels, the chips, Compare
  with real CS2 captures, dark and light. README images retaken on the dev PC in IBM Plex
  (1200 × 960, `tools/window_shots.py docs/images --readme`, 2026-11-30); the tool registers
  Plex and stops on a fallback. The visible-channel fit checked by Melvin; 125% and 150%
  checked through `tools/window_shots.py` (2026-11-30).
- The Summary page reads as one column: verdict with the split bar and each part's busy time,
  readouts under FRAME RATE / LATENCY legends, a bundle's runs, the scope with its hitches line,
  then the checks. The Details panel is gone (its numbers sit next to what they explain).
- Contributor ID (since 2026-12-01): the rail's foot shows it under Sharing, with sharing on or
  off: the first 16 hex characters of SHA-256(`frametrace-contributor:` + install ID)
  (`share.public_key`), which the inbox now uses as the key too (`common.ts`, a test keeps them
  equal), so showing it asks nothing of the server. The install ID is made at first start and
  never shown (it deletes the data). A click copies the ID and opens `contributors/<ID>.md` on
  the dataset's data branch, or the contributors list when nothing was sent under it. The old,
  salted keys move to the new ones on an install's next share (`renames`; the export moves the
  files). Seen in `tools/window_shots.py` on Linux; not checked on the dev PC yet.
- Live services: a Supabase inbox (project `frametrace`, eu-north-1) receives opt-in shared
  captures; a daily export publishes them to `melle62/frametrace-data`, started at 02:23 UTC
  by the inbox's pg_cron (GitHub ran its own schedules 8-11 hours late). When the export has
  published, the inbox wakes Ari's "Frametrace data ready" routine on Grok Bot, which runs the
  Bots' daily chain, and starts the aggregate workflow, which opens a PR that updates the game
  skills' community-data tables (`docs/data.md`, "The daily release").
- Skills: `frametrace` (general, runs game studies) and `frametrace-cs2` (tested on one PC).
- System tweaks (since 2026-12-01, `docs/project/system-tweaks.md`): the top bar's System
  tweaks button opens a page with 22 Windows settings in six groups (`tweaks.CATALOG`; 19 more
  taken out in the safety review sit in `tweaks.RETIRED`, restore only), a switch each, Restore
  and Restore all. Under the groups: per-game tweaks for the captured games
  (`tweaks.GAME_TWEAKS`, bound to an exe: `game_fso@<exe>`), and on Windows 11 a pointer to the
  Do Not Disturb game rule; above them, on a two-CCD X3D CPU, a read-only X3D check
  (`tweaks.x3d_check`). A tweak gated for this PC's hardware (`tweaks.GATES`: two-CCD X3D, laptop,
  Intel hybrid on Windows 10, RAM, hard disk, Windows build) reads "not for this PC" and has
  no switch; presets never apply one. Frametrace saves exactly what was there before it changes a
  setting (`%APPDATA%\Frametrace\tweaks.json`, plus `restore-tweaks.cmd` beside it) and
  Restore writes that back. Not elevated, HKCU tweaks switch in the window and the rest
  run through the elevated helper (one UAC prompt, `--store` the user's `tweaks.json`).
  Every capture records every tweak's state (`system.tweaks`), so runs are named after a
  tweak's change; `quality` keeps tweak pairs out of baselines and in-game costs
  (`Pair.tweak_changes`, `usable_for_tweaks`). Presets (`tweaks.PRESETS`, shipped empty) apply
  several tweaks in one go for a goal; they are filled from Melvin's benchmarks
  (`docs/project/system-tweaks.md`, "Presets"). The test queue (`testqueue.py`, saved in
  `queue.json`) is Melvin's, shown only with `"test_queue": true` in settings.json: a
  baseline, each ticked tweak switched, measured and put back, then the baseline again; it
  survives a restart of Windows (Restart now reopens Frametrace through RunOnce). Two modes:
  Quick test (default: `systest.py`, Frametrace's own 12 s test of Sleep(1), timer wake-up
  delay and a 240 Hz frame loop, in its own process, unattended; results saved to
  `Documents\Frametrace\system-tests\`) and Benchmark (he records N runs per step; they land
  under one baseline and the baseline page ranks them). Each finished tweak's result stays on
  its row (`testqueue.remember`, `%APPDATA%\Frametrace\tweak-results.json`). Tested on Linux with a fake Windows
  and on CI's Windows with a test key; not checked on the dev PC yet.
- Sharing system tests (the PR after #44; nothing deployed until Melvin approves): with sharing
  on, a finished quick test goes to the inbox as kind `systest` (`share.systest_bundle`,
  consent version 2, PRIVACY.md "A system test"); the inbox needs migration
  `20261201000002_frametrace_systest.sql` and the new `share` function, the dataset's export
  writes `systests/<cpu>/...` (a melle62/frametrace-data PR), and `tools/aggregate.py` fills
  `docs/tweak-data.md` from them and from game pairs in which one tweak changed.
- The team's docs live in `docs/project/` (moved from the claude.ai Project, which syncs the
  repo), daily improvement reports in `docs/reports/`, each AI's instructions in `bots/`.
- Extensions (PR #49, 2026-12-02; `docs/extensions.md`): add-ons in their
  own repos that drive Frametrace through `frametrace/extension.py` only (launch a Steam game,
  bring its window to the front (PR #57), follow its log, back up and edit config files with
  crash-safe restore, marked recordings, bundles).
  `python -m frametrace ext list|install|remove|run`. An installed extension shows
  on its games' profile pages in the window, with its options (manifest `options`), Start, its
  lines as they come and Stop (PR #54); grouped options sit under the row, each `group` under
  its heading as a grid (`gui.flow`) or, with `row` and `column`, a table; a `multi` option
  picks several values; an extension's `preview(look, argv)` shows its plan under the options,
  redrawn as they change, with Start beside it (PR #63). A `choice` with `add` is a list the
  user adds to: Add asks for one line, the extension's `add_choice(look, arg, text)` reads it
  into a choice, the window keeps it in `settings.json` (`ext_choices`) and Remove takes it out
  again (Auto CS2 Benchmark's Map list: any Workshop map by its ID and name; PR #67). Windows
  doesn't sleep or turn the display off while an extension runs (`process.keep_awake`, PR #64).
  The top bar's Market installs, updates and removes them: official ones from
  `melle62/frametrace-market`'s `index.json` (a commit and a content hash each, checked before
  install), custom ones from a GitHub address after a warning (PR #55, `frametrace/market.py`).
  The window looks at the captures folder every 2 s and lists runs saved outside it (an
  extension's) as they land (PR #53); `report.md` lists a marked scene's sections.
  A recording can `stop()` as its run ends and `finish()` after the game closes; `finish()` also
  takes the game's own report (`result.json` `game_report`, with PresentMon over the same span).
  A marked recording runs PresentMon with `--qpc_time` and is cut to the window the extension
  marked on the same clock (`clock.py`): its sections are measured, joined end to end (what lies
  between them, such as a camera cut, is left out), each with its own numbers (`sections`).
  The first extension is Auto CS2 Benchmark (`melle62/frametrace-cs2-auto`), on the Frametrace
  CS2 benchmark map. Not checked on Windows yet.
- Not yet: game skills for DayZ and Forza Horizon 6, a settings reader for Forza Horizon 6
  (ForzaTech), settings readers checked on a real Unreal or Unity game, a packaged `.exe`.

## 3. Hard rules

CI, the tests and the PR template check most of these. Breaking one means the PR won't merge.

1. **No game-specific code in `frametrace/`.** The core works from PresentMon data and system
   info only. Settings readers are per engine (Source 2, Unreal, Unity), never per game. Game
   knowledge lives in `skills/frametrace-<game>/SKILL.md`, and in extensions, which live in their
   own repos and use only `frametrace/extension.py` (`docs/extensions.md`).
2. **PresentMon column names only in `frametrace/columns.py`.** Everything else uses its
   canonical names. PresentMon has three CSV schemas; `columns.py` detects them from the header.
3. **Stdlib only at runtime.** Ask Melvin in an issue before adding any dependency. Dev-only
   tools may use `pytest`, `ruff`, `pillow`, `fonttools`, `uharfbuzz`.
4. **Python 3.10 compatible.** CI runs 3.10 and 3.13; the dev PC runs 3.15. No `tomllib`, no
   `ExceptionGroup`/`except*`, no `type X = ...`, no `def f[T]` generics.
5. **`result.json` is a contract.** Reports and comparisons render from saved result dicts only,
   so captures from older versions must still open, render and compare. New fields are
   optional; readers use `.get()` with a sensible default. Edits to a saved `result.json` go
   through `result.json.tmp` and `os.replace`.
6. **Generated files are never edited by hand:** `frametrace/skill_index.py` and the shared-rules
   copies in game skills (`python tools/sync_skills.py`), the `frametrace:community-data`
   tables and `docs/tweak-data.md`'s `frametrace:tweak-data` block (`tools/aggregate.py`),
   README images (`tools/window_shots.py`, `tools/brand.py`).
7. **The answer templates** `report.REPORT_ANSWER` and `report.COMPARE_ANSWER` must equal the
   templates in `skills/frametrace/SKILL.md`, every line under 56 characters
   (`tests/test_skills.py`).
8. **Privacy.** Settings readers drop keys that look like accounts, IDs, tokens or e-mail, and
   values with paths, `@` or over 60 characters; user folders become `%USERPROFILE%`. Changing
   what sharing sends means: the field in `share.capture_bundle()`, `comparison_bundle()` or
   `systest_bundle()` with a test, a line in `PRIVACY.md`, and `share.CONSENT_VERSION` raised
   if people would want to know first. Never commit keys, tokens or `.env` files.
9. **Only Melvin merges to `main`.** Work on a branch, open a PR, run `pytest` and
   `ruff check .` first.

Melvin's standing decisions (follow them, don't re-argue them):

- Skills change only through a PR Melvin merges. Measured numbers come from the daily shared
  data (`tools/aggregate.py`) or from runs Melvin names himself; research goes in tagged
  "guide" with a link. Don't put your own finding from one session into a skill; write it up
  and let Melvin decide.
- CS2: never suggest Dynamic Shadows "Sun Only" (a competitive disadvantage) or Global Shadow
  Quality "Low" (Medium is the lowest; Low's shorter player-shadow distance isn't worth it).
  Keep Boost Player Contrast on.
- Answers stay short: one code-fenced block, what to change and what the last change did.
- The UI stays "elegantly simple". Collect all shared data; only trusted data reaches skills.
- The goal stays out of the captures rail: it shapes the report for the AI, not the benchmark.
- Users will keep Discord running: recommend Discord settings that cut its cost, each one
  benchmarked first, instead of telling them to quit it.
- System tweaks (2026-12-01): never a tweak that turns off a security protection (CPU
  mitigations, VBS or memory integrity, Defender, SEHOP, kernel patches), and no network
  tweaks until Frametrace can measure the network. Every tweak restores exactly what was there;
  one that can't isn't added. `tests/test_tweaks.py` checks the catalog. Users don't benchmark
  each tweak: they get presets built from Melvin's queue runs; the queue stays his.
- Every PR ends "ready for Melvin" with its docs up to date; smaller improvements are done in
  the loop, never left as "optional" for him. He comments or merges (section 9).

## 4. Setup and commands (Windows, PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
python tools/get_presentmon.py      # pinned PresentMon into bin/, SHA-256 checked
pytest                              # if activate is blocked: .venv\Scripts\python.exe -m pytest
ruff check .                        # line length 100, target py310

python -m frametrace                # the window (or Frametrace.bat)
python -m frametrace report CAPTURE.csv --goal lows
python -m frametrace compare A B --goal target --target 144
python -m frametrace inspect CAPTURE.csv
python -m frametrace share-preview CAPTURE_FOLDER   # or a system test's .json file
python -m frametrace tweaks         # every system tweak and its state; on|off|restore ID...
python -m frametrace tweaks restore --all   # put back everything Frametrace changed
python -m frametrace systest        # the quick system test (Windows): timers, wake-up, frame loop
python tools/registry_reads.py --all  # which Windows files name the retired tweaks' values
python -m frametrace ext list       # extensions: install FOLDER, remove ID, run ID [ARGS...]
python -m frametrace ext hash FOLDER  # an extension's content hash, for the Market's index

python tools/sync_skills.py         # after editing the shared rules or a skill's process names
python tools/sync_skills.py --check
pip install pillow
python tools/window_shots.py shots  # every view, dark and light, from synthetic captures
# it registers IBM Plex and stops if a type role falls back; Linux Tk can't load Plex Medium
# and SemiBold, so there add --allow-fallback (a layout check, not images to publish)
```

Recording needs admin rights or membership of "Performance Log Users" (set up on the dev PC).
Captures are saved in `Documents\Frametrace\captures\<date>-<game>\` (raw CSV, `result.json`,
`report.md`, `trace.json`). Window settings: `%APPDATA%\Frametrace\settings.json`; sharing
state: `shared.json` next to it. `window_shots.py` never reads the user's real captures and
never talks to the server.

## 5. Code map

Data flow: hotkey → `capture` starts PresentMon → `process` picks the game → `columns` maps the
CSV → `analyze` computes stats → `game` and `gamesettings` identify the game and read its
settings → `report.build_result` saves `result.json` → `report` renders the prompt and
comparisons → `summary` words the window → `gui` shows it.

| Module | Job |
|---|---|
| `gui.py` | the window (about 4,000 lines, the main conflict hotspot) |
| `feed.py` | the captures list: rows, user bundles, baseline layers, names, bases, and the game profile |
| `theme.py`, `instruments.py` | design tokens; scope, readouts, lamps, buttons (`theme.px` scales for DPI) |
| `summary.py` | window wording, goal verdicts, settings changes, names and groups |
| `report.py` | the report as a prompt, checks, `result.json`, compare, answer templates |
| `goals.py` | the five goals: what each measures, asks for, and which metric decides "better" |
| `analyze.py` | frame stats, lows, hitches, bottleneck split, cap detection, PC latency |
| `columns.py`, `process.py`, `presentmon.py`, `download.py` | PresentMon schema, game pick, driving and downloading it |
| `capture.py`, `hotkey.py`, `trace.py` | recording controller (also marked recordings cut to a window), `RegisterHotKey`, the scope's compact trace |
| `extension.py`, `clock.py` | the extension API and loader (`docs/extensions.md`); the performance counter marks share with PresentMon |
| `market.py` | the Market: the official index, GitHub downloads checked against it, custom extensions |
| `game.py`, `gamesettings.py` | game name (Steam manifest, exe version, title), engine, settings readers |
| `sysinfo.py` | CPU, GPU, RAM vs kit, BIOS, displays, power plan, Game Mode, HAGS, memory integrity |
| `share.py`, `quality.py` | opt-in sharing (scrubbing, upload, delete); trust scores |
| `tweaks.py`, `testqueue.py`, `systest.py` | system tweaks: catalog, exact snapshot and restore, elevation; the test queue; the quick system test |
| `skill_index.py` | generated: process name → game skill, for the report's `Skill:` line |

Elsewhere: `skills/` (AI skills), `design/frametrace-design/` (design system), `server/supabase/`
(inbox: migrations and edge functions), `tools/` (setup, probe, sync, aggregate, images),
`docs/presentmon.md` (PresentMon findings, thresholds), `docs/data.md` (data pipeline),
`docs/tweak-data.md` (generated: what the dataset says about each tweak),
`docs/extensions.md` (the extension API).

Numbers to know: compare noise bands (from two identical CS2 runs) are 1% for average and
median, 3% for lows and P99, 5% for 0.1% low and worst second, 15% for max frame time, 0.2 pp
for hitch time, 3%/5% for PC latency median/P95, 3 pp for seconds at target. A hitch is a frame at least 2× the median of 30
neighbours on each side and at least 4 ms longer. GPU-limited means GPU busy ≥ 90% of the frame.

## 6. UI work

Read `design/frametrace-design/SKILL.md` and `references/components.md` first. The essentials:
warm graphite panels, **yellow only for the trace and the swatches that name it, the primary
button, the focus ring and the selected row's edge** (#F5C518; focus and the edge are brass
#7F6100 in light mode); an active tab, a switch, a checked item, progress, a drop target and
the wordmark's glyph are `text1`. Cyan is always the GPU, magenta always the CPU, warnings
orange (never yellow). IBM Plex
Sans for words, **Plex Mono for every number**. No gradients, no radius above 4 px, no shadows
on panels, no toast popups for capture results (a copy confirms in the action row's note),
no hype words. `text4` is for disabled controls and decorative
separators only; anything someone reads, placeholders and `---` included, is `text3` or
stronger, and `text3` reads `text2` on `surface2` (a hovered or selected row) (WCAG AA). Form
controls draw their edge in `border_control` (3:1). Padding and gaps read `theme.sp()` steps,
never a pixel literal. Change the design system
model first (`design-model.yaml`, then the references and previews), and pass hue's validator
(`node <hue>/scripts/validate.mjs design/frametrace-design`, github.com/dominikmartn/hue);
a colour or spacing change in `theme.py` must match the model (`tests/test_design_model.py`).
Document a new component in `components.md`. Then run `tools/window_shots.py shots` and look
at every view in dark and light.

## 7. Skills and data

- `skills/frametrace/SKILL.md` holds the shared rules between `frametrace:shared-rules` markers.
  Edit them there only, then run `tools/sync_skills.py`.
- A new game gets a skill only after a game study meets the readiness bar in the general skill.
  Start from `skills/game-skill-template.md`. See `skills/README.md`.
- Measured numbers name the system, resolution, scene and runs. Guide claims say "guide" with a
  link. Everything else goes under "Not measured yet".
- Only one-change comparisons count as a setting's cost (`tools/aggregate.py`).

## 8. The dev PC

Ryzen 7 7800X3D, RTX 4070 Ti Super, 32 GB DDR5-5600, ASUS TUF B650-PLUS WIFI, a 1440p 280 Hz
OLED (primary) and a second monitor in portrait at 260 Hz, Windows 11 Home 26H2 (custom
debloated, memory integrity on), Python 3.15. On this debloated Windows, Python's HTTPS can fail
certificate checks: downloads and uploads fall back to `curl.exe` (hashes still checked). The
7800X3D's integrated Radeon shows up as a second GPU. CS2 is tested on FPSfrequency's FPS
Benchmark workshop map and on Anubis Deathmatch. Discord's Hardware Acceleration caused CS2's
hitchy runs (a hitch every ~105-110 ms; 1% low 229 FPS with Discord quit, 155 with it on, 214
with Hardware Acceleration off). The Grok Bot window draws ~224 frames/s: close it while
benchmarking. PowerShell's execution policy blocks `.venv\Scripts\activate`: call
`.venv\Scripts\python.exe` directly. Screenshots Claude takes through computer use shift colours
on this HDR OLED (#F5C518 reads #E9F91C, light greys clip to white): judge colours from
`tools/window_shots.py` images, which grab exact pixels.

## 9. Two AIs, one repo

| | Claude | Grok Bot |
|---|---|---|
| Runs in | claude.ai Project "Frametrace" and cloud sessions; on the dev PC (its files and screen) through the Claude desktop app while Melvin has it open | a cloud computer, also while the PC is off |
| Knows | the full history (`docs/project/`), Melvin's skills, Supabase | this file, `docs/project/`, `bots/`, the public repo and dataset, the web |
| Does | big features end to end, design, data analysis, Windows checks on the dev PC, and the task "Frametrace PRs" (`bots/claude.md`): reviews skill PRs, works report PRs | two Bots: Research (dataset + web → study logs, the daily improvement report) and Skills (study logs → PRs on `skills/`; opens the report PR) |
| Can't | in a cloud session: run the window, PresentMon or a game (Linux, no GPU) | run Frametrace or a game; touch app code |

How work moves between them:

1. **The pull request is the handoff.** Its description says: what changed and why; how it was
   tested (commands, and "on Windows: yes/no"); **Not checked on Windows** (a list: Claude goes
   through it on the dev PC, or Melvin does); follow-ups; and `Made with: Claude | Grok Bot`.
2. **One agent per branch.** Never commit to another agent's branch unless Melvin asks.
   Branch names: `feature/<slug>` or `fix/<slug>`. Two exceptions: a report PR
   (`feature/report-<YYYYMMDD>`) is opened by the Skills Bot and worked by Claude, and
   Claude's task may finish any open Claude PR.
3. **Check before you start.** `git fetch`, then look at open PRs. If one touches the files you
   need (above all `gui.py`, `report.py`, `summary.py`, `skills/frametrace/SKILL.md`), stop and
   ask Melvin, or build on that branch with his OK.
4. **Small PRs, rebased on `main`** before review. Claude's task "Frametrace PRs" picks up
   every open PR on a `feature/` branch on its own (`bots/claude.md`); nobody pastes links.
5. **Keep the docs true, in the same PR.** A PR that changes the state in section 2, a rule or
   a command updates this file. Every PR adds `docs/project/log/<YYYY-MM-DD>-<slug>.md` and
   fixes any `docs/project/` doc it makes wrong; Claude folds merged entries into
   `docs/project/handover.md` daily. The claude.ai Project syncs the repo, so no doc is kept
   anywhere else.
6. **Grok Bots stay in their lanes.** The Research Bot only reads (the dataset, the web) and
   keeps one study log per game in the general skill's format, every entry tagged measured
   (community), seen (dataset), guide (with a link) or unknown. The Skills Bot turns those logs
   into PRs that change `skills/` only (through a Cursor cloud agent), plus each PR's
   `docs/project/log/` entry, and opens the daily report PR (only its `docs/reports/` file):
   never app code, never the community-data tables.
   Measured numbers in a skill still come only from `tools/aggregate.py`.
7. **Instructions live in `bots/`.** Each AI reads its standing instructions from `bots/` on
   `main` every run (`bots/README.md`). Change them through a PR like any other file.

## 10. Task queue

**Windows and real hardware** (Claude on the dev PC through the Claude desktop app, or a
checklist Melvin runs; code-only Windows work is tested on CI's `windows-latest`), roughly in
order:

1. Windows checks of PRs: `pytest` (GUI tests included) on the dev PC's Python 3.15, then the
   PR's "Not checked on Windows" list, reported in the PR. Open now: the hand checks in
   section 2 (PR #11, #13, #28: dragging, a bundle's chevron, the rail's edge), plus bundling
   the 7800X3D baselines again. The extension API: a marked recording on real PresentMon
   (`--qpc_time` columns, the window), `ext install`/`run`, and Auto CS2 Benchmark's first runs
   on the Workshop map (its README's "First runs" list).
2. Labels, groups and delete to the Recycle Bin (`SHFileOperationW`) on Windows; the
   `TextDialog` title bar.
3. The window on real hardware: Compare with real captures, the sharing foot row and its
   Contributor ID link (hover, focus ring, click). (Light mode, 125% and 150% and every view
   were checked with real Plex on 2026-11-30, design audit stage 5; light mode by eye is still
   Melvin's.)
4. Settings readers on a real Unreal game and a real Unity game installed on the PC: find the
   files, compare with what Frametrace reads, fix the reader (per engine, not per game).
5. CH2 drawn under CH1 on GPU-limited captures (check by toggling CH1 off).
6. HAGS state through D3DKMT (ctypes), since its registry value is missing on the dev PC.
7. System tweaks on the dev PC (`docs/project/system-tweaks.md`, "Not checked on Windows"):
   switch and restore one tweak of each kind, elevated and not; the UAC helper; the restore
   script; the page at 125% and 150%; then a whole test queue with a restart tweak.
8. Later: package as an `.exe` with PyInstaller (PresentMon, its notices, fonts, icon).

**Claude:** the Windows queue above; review the Skills Bot's PRs; game studies for DayZ and
Forza Horizon 6 with the general skill (Melvin does the runs); next engine readers (ForzaTech
for FH6 first: the file and its menu map are in `docs/project/fh6-config.md`); data checks
after exports; the daily report PRs (`bots/claude.md`, section 2).

**The daily chain** (since 2026-11-30): when the export has published (about 03:25 Stockholm, 04:25 in summer),
the inbox wakes Ari, who runs the Bots' daily work in order, each step once the one before has
finished: Research digest, Research game run, Skills PRs, Research improvement report, Skills
report PR. Ari's 07:30 fallback starts it with "EXPORT LATE" if no wake came
(`docs/project/ai-team.md`).

**Grok Bot, Research:** a daily digest of the shared dataset (the chain's first step), a daily
game-research run (Forza Horizon 6, then DayZ, then CS2 updates) and a daily improvement report
(`docs/project/improvement-report.md`). The report's tests are
Melvin's benchmark queue. Engine findings go to its Reader notes,
which become per-engine settings readers here.

**Grok Bot, Skills:** plans changes to `skills/` from the study logs and hands each one to a
Cursor cloud agent, which opens one PR per game (branch `feature/skill-<slug>-<date>`, with its
`docs/project/log/` entry) after `tools/sync_skills.py --check`, `pytest` and `ruff check .`.
Claude reviews each PR in a loop until "ready for Melvin"; Melvin merges. As the chain's last
step it opens the day's improvement report as a PR (`feature/report-<YYYYMMDD>`, only
`docs/reports/<YYYY-MM-DD>-improve.md`). No GitHub token sits
on the Bots' shared computer; a ruleset on `main` requires a pull request.

## 11. Ideas, not decided

Don't build these without Melvin's go. Open an issue or ask.

- A local MCP server in Frametrace that gives an AI a live performance feed while playing (F10
  start/stop): the AI suggests a setting, the run is captured, results go into the app's data
  and are shared if sharing is on. Meant especially for games like DayZ with no good benchmark.
- Typing or pasting in-game settings into Frametrace for games without a reader.
- A capture note when hitches repeat at a steady interval (seen in CS2: one every ~105 ms,
  from Discord's Hardware Acceleration), and an app check that names other apps drawing frames
  during a capture (already in PresentMon's CSV).
- Pinning a base in Compare; showing scene correlation and a contributor's quality level.
- Flagging an enabled integrated GPU; filtering cosmetic Source 2 `r_` convars.
- The AI's answer as a styled card; skills that read a pasted "Frametrace profile" (PR #8).
- Pro features later: built-in AI analysis with an API key, saved history and graphs.

## 12. Writing

Plain English, short sentences. Claim first, then the number, with its unit. No hype ("blazing",
"ultimate", "insane"). Commit subjects describe the outcome in sentence case, no prefix, no
trailing period, for example "Skip shipped convar defaults; correct the CS2 results".
