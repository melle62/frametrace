<p align="center">
  <img src="docs/brand/banner.svg" width="100%" alt="Frametrace. Answers, not graphs. A frame-time trace on an oscilloscope screen with four readouts from a CS2 run: 426.7 FPS average, GPU-limited on 93% of frames, 199 FPS CPU-side 1% low, 6.8 ms PC latency.">
</p>

<p align="center">
  <a href="https://github.com/melle62/frametrace/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/melle62/frametrace/ci.yml?branch=main&style=flat-square&label=CI&labelColor=1C1C1A"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-3A3A36?style=flat-square&labelColor=1C1C1A"></a>
  <img alt="Windows 10 and 11" src="https://img.shields.io/badge/windows-10%20%7C%2011-3A3A36?style=flat-square&labelColor=1C1C1A">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3A3A36?style=flat-square&labelColor=1C1C1A">
  <img alt="PresentMon 2.6.0" src="https://img.shields.io/badge/presentmon-2.6.0-3A3A36?style=flat-square&labelColor=1C1C1A">
</p>

Pick what you want to improve: a higher average FPS, higher 1% lows, lower latency, less
stutter, or a target FPS at the best quality. Frametrace benchmarks the game while you play,
finds out which game it is and reads its current graphics settings, and writes one report that
is a ready-made prompt. Paste it into any AI and get the in-game settings to change for your
goal. Change them, run again, and the comparison tells you whether it helped and what to try next.

<table>
  <tr><td><b>Games</b></td><td>Any game PresentMon can see: <code>DX11</code>, <code>DX12</code>, <code>Vulkan</code>, <code>OpenGL</code>. Any engine, any launcher, no per-game setup.</td></tr>
  <tr><td><b>Capture</b></td><td>Intel <a href="https://github.com/GameTechDev/PresentMon">PresentMon</a> <code>2.6.0</code> reads frame events from Windows. No injection, no overlay.</td></tr>
  <tr><td><b>Accuracy</b></td><td>CS2 benchmark map: CPU-side 1% low within <code>1.5%</code> of the game's own VProf counter. Two runs of the same <code>100 s</code> came out <code>0.2%</code> apart.</td></tr>
  <tr><td><b>Overhead</b></td><td>CS2 ran <code>512.7</code> FPS while recording, <code>515.3</code> FPS in earlier runs without it.</td></tr>
</table>

> **Status: alpha.** Capture, analysis, goals, game detection, report and compare work. In-game
> settings are read for Source 2 (CS2), Unreal Engine and Unity games; for others the report asks
> the AI to get them from you. See the [roadmap](#roadmap).

<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/images/window-light.png">
  <img src="docs/images/window-dark.png" width="100%" alt="The Frametrace window for a CS2 capture: verdict, readouts, the scope with FPS over frame time, and checks">
</picture>

<sub>The window with synthetic demo data shaped like a CS2 benchmark run. It follows your GitHub
theme: dark by default, light in light mode.</sub>

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/how-it-works-dark.svg">
  <img src="docs/brand/how-it-works-light.svg" width="100%" alt="How Frametrace works. 01 Capture: press F10 in game. 02 Measure: PresentMon records every frame for 30 s or until F10 again. 03 Verdict: GPU-limited, 93% of frames. 04 Report: one short report, copied to the clipboard, to paste into any AI.">
</picture>

Frametrace finds the game on its own: the window in front when you press the hotkey, or the
process that drew the most frames. It names the game from its Steam entry or the exe, and reads
the current graphics settings from the engine's config (Source 2 video config, Unreal
`GameUserSettings.ini`, Unity PlayerPrefs). Account names, IDs and paths are left out. One report
holds everything below, led by your goal and a task for the AI.

| Goal | Measured by |
|---|---|
| Higher average FPS | Average FPS, with the 1% low as a guard |
| Higher 1% lows | 1% low, 0.1% low, CPU-side 1% low |
| Lower latency | PC latency (NVIDIA Reflex games), else frame time, VSync and caps |
| Less stutter | Time in hitches, 0.1% low, worst frame |
| Hit a target FPS | Share of seconds at the target and the 1% low; headroom goes into quality |

| Readout | What it answers |
|---|---|
| Average FPS, 1% low, 0.1% low, worst second | How fast, and how even |
| CPU-side 1% low | The same low an in-game counter such as VProf shows |
| P99 frame time, hitches | The frames you feel. A hitch is `2x` its neighbours and `4 ms` longer. |
| GPU-limited / CPU-limited / waiting | What each frame waited for, and how fast the GPU alone could go |
| PC latency, median and P95 | Input to frame sent, in games with NVIDIA Reflex |
| Display path | API, present mode, VSync, tearing, frames never shown |
| Game | Name, Steam app and build, version, engine, graphics API |
| In-game settings | The game's current graphics settings, read from its config |
| System | CPU, GPU and driver, RAM speed vs. the kit's rating, board, BIOS, displays |

The bottleneck tells the AI which settings can move the frame rate in that scene: GPU-heavy
ones (resolution, upscaling, shadows) when the GPU limits, CPU-heavy ones (view distance,
crowds, physics) when the CPU does. Automatic checks flag what to fix before touching game settings: RAM below its rated speed
(EXPO/XMP off), single-channel RAM, a display below its maximum refresh rate, frames through the
desktop compositor, VSync, FPS caps, power plan, Game Mode, HAGS and memory integrity. Compare
mode lays two captures over each other, before and after a settings change: whether B is better
for your goal (outside run-to-run noise), which in-game settings changed, both runs' FPS and
frame-time traces on one screen, every metric from A to B, and what changed in the system. Its
text is a follow-up prompt: keep the change or not, and what to try next.

## Use it (Windows 10/11)

You need Python `3.10` or newer. Nothing else: the window is plain tkinter and bundles its fonts.

```powershell
python -m frametrace              # or double-click Frametrace.bat
```

On first start the window offers to download PresentMon (Intel's free capture tool, checked
against a pinned SHA-256). Recording needs administrator rights or membership in the
"Performance Log Users" group, and the window offers both. Then:

1. Pick your goal next to the Copy button (and a target FPS for "Hit a target FPS"; empty uses
   your display's refresh rate). It only shapes what the report asks the AI: you can change it
   after a run and copy again.
2. Start a game, go to a repeatable scene (a benchmark mode, a replay, a fixed route) and press
   <kbd>F10</kbd> (change it under Recording in the window). You'll hear a beep.
3. Play normally. Recording stops after the chosen length (`30 s` by default), or when you press
   <kbd>F10</kbd> again in manual mode.
4. The result appears in the window, and the report is already on your clipboard. Paste it into
   any AI and ask away: it already says what you want and what to answer.
5. Change the 1–3 settings it suggests, capture the same scene again, select both captures and
   copy the comparison back into the same chat.

**The scope** under the numbers draws the run over time: FPS on top, frame time under it, each
on its own scale so both read. The frame-time graph shows the median with its 5th–95th
percentile band, GPU busy (cyan) and CPU busy (magenta) per frame, and every hitch is marked down
both graphs. Click `FPS`, `CH1`, `CH2` or `CH3` to hide one; the graphs rescale to what's left.
In Compare, A sits under B in grey in both graphs.

Captures are saved in `Documents\Frametrace\captures` and listed on the left under their game,
one row per run. Each row is named after what changed from the row before (`shadow_quality 2 →
1`, `RAM speed 4800 → 5600 MT/s`) unless you rename it, and shows the number for your goal and how
it does against the base (the oldest comparable row, or the one you pin): `+7.5%`, `-1.3%`, or
`SAME` inside run-to-run noise. **Drag a run onto another run** to bundle repeats of the same
setup: the bundle (`×3`) counts as one result, the mean of its runs, and a run far from the others
is left out (`×2/3`). Open a bundle with its arrow to see its runs as a tree; drag a run out onto
the heading to take it out, onto a group's heading to move it there, or onto its game's heading
to take it out of the group. **Make a run or bundle your baseline** (right-click › Make baseline)
to measure a tuning session against it: drop runs on the baseline's header and they sit under it,
each named after what it changed from the baseline, and clicking one compares it with the
baseline right away. Click the baseline's header for the whole session on one page: every change
against the baseline, best first for your goal. <kbd>Ctrl</kbd>+click a second row to compare any two. Click a game's
name for its **profile**: the best setup you've measured for your goal (or the one you chose with
*Use as my settings*), how it differs from the base, and what each tested change did on your PC,
with Copy profile for the AI. Right-click a row for the same moves (bundle with the selected row,
unbundle, measure against a baseline, move to a group) and to rename it, set it as the base, open
its folder, copy its report
or delete it. Deleted captures go to the Recycle Bin.

**Sharing (optional).** On first start the window asks whether to share your captures,
comparisons and system tests with the open
[Frametrace dataset](https://github.com/melle62/frametrace-data). It sends the measurements, the
game and its settings, and your hardware, never names, account IDs, file paths or the other apps
you had open. The reliable runs end up as **Community data** in the game skills, so the AI can
see what a setting costs on hardware like yours, and system tests in
[docs/tweak-data.md](docs/tweak-data.md), for the tweak presets. Turn it off or
delete what you shared at any time from the left rail. Details: [PRIVACY.md](PRIVACY.md) and
[docs/data.md](docs/data.md).

| Keys | |
|---|---|
| <kbd>F10</kbd> | start or stop a capture, in any game, even fullscreen |
| <kbd>↑</kbd> <kbd>↓</kbd> | previous or next capture |
| <kbd>Ctrl</kbd>+<kbd>C</kbd> | copy the report (or the comparison) |
| <kbd>Ctrl</kbd>+<kbd>Tab</kbd> | next tab: Summary, Report, Game, System, Compare |
| <kbd>Ctrl</kbd>+<kbd>O</kbd> | open the capture's folder |
| <kbd>F2</kbd> | rename the selected row (every run in it) |
| <kbd>Delete</kbd> | delete the selected row's runs (asks first, they go to the Recycle Bin) |
| <kbd>Ctrl</kbd>+click, <kbd>Ctrl</kbd>+<kbd>G</kbd>, <kbd>Esc</kbd> | add a row to the selection, group the selected rows, clear the selection |
| <kbd>Tab</kbd>, <kbd>←</kbd> <kbd>→</kbd>, <kbd>Space</kbd> | move between controls (a 1 px ring shows where you are), switch tabs, flip a scope chip |

The window follows Windows' display scale (checked at 100%, 125% and 150%) and opens inside
the screen, above the taskbar.

Command line: `python -m frametrace report capture.csv` analyzes an existing PresentMon CSV,
and `python -m frametrace compare before after` compares two saved captures. Both take
`--goal avg_fps|lows|latency|stutter|target` and `--target 144`.
`python -m frametrace share-preview <capture folder>` prints exactly what sharing would send
(give it a system test's `.json` file for that).
`python -m frametrace tweaks` lists the system tweaks and their state;
`python -m frametrace systest` runs the quick system test (timers, wake-up delay, a frame loop).

**System tweaks.** The top bar's System tweaks button lists Windows settings guides recommend
for games (power plan, core parking, timers, HAGS, memory compression and more), each with a
switch, what it changes and what it costs. Frametrace saves what was there before it changes
anything, and Restore puts exactly that back. Presets apply the tweaks that measured better
together for a goal in one go, and put them back in one go. No tweak turns off a security
protection, and nothing touches the network.

For PresentMon details (CSV formats, permissions, anti-cheat), see
[docs/presentmon.md](docs/presentmon.md).

## Repo layout

```
frametrace/          core package, game-agnostic (no game-specific code, ever)
  gui.py             the window (tkinter, bench-instrument design)
  theme.py           design tokens: colors, IBM Plex fonts, ttk styles
  instruments.py     scope, readouts, lamps, buttons drawn with plain tk widgets
  summary.py         wording of the summary view (verdict, split legend, readouts, goal verdict)
  goals.py           tuning goals: what each one measures and asks the AI for
  game.py            which game: Steam manifest, exe version info, engine
  gamesettings.py    current in-game settings from engine configs, personal data filtered
  trace.py           compact FPS and frame-time trace for the scope (trace.json)
  capture.py         recording controller: PresentMon start/stop, game pick, saving
  hotkey.py          global hotkey (RegisterHotKey)
  analyze.py         frame stats + CPU/GPU bottleneck
  sysinfo.py         CPU/GPU/RAM/BIOS/display/Windows settings
  report.py          the report as an AI prompt, checks, JSON result, compare mode
  columns.py         PresentMon CSV schema detection → canonical column names
  process.py         foreground process + automatic game detection
  presentmon.py      locating and driving PresentMon
  download.py        PresentMon download with hash check
  share.py           opt-in sharing: what's sent (and scrubbed), upload, delete
  quality.py         how far a shared capture, comparison or contributor can be trusted
  tweaks.py          system tweaks: what each changes, exact snapshot and restore
  testqueue.py       the test queue that measures tweaks for presets
  systest.py         the quick system test: timers, wake-up delay, a steady frame loop
  assets/            window icon; fonts/: IBM Plex Sans and Mono (SIL OFL 1.1)
design/              the Frametrace design system (hue skill: tokens, components, previews)
skills/              AI skills: a general one, one per tested game (CS2), the template
tools/               setup, probe, icon and README image scripts; aggregate.py (dataset → skills)
server/              the data inbox (Supabase migrations and edge functions)
tests/               pytest suite and fixtures (the window's tokens are checked against the design model)
docs/                PresentMon findings, the data pipeline, README images (docs/images, docs/brand),
                     the team's docs, PR logs and the design audit (docs/project)
bin/                 PresentMon goes here (not committed)
```

## Roadmap

- [x] Repo, license, sponsor button
- [x] PresentMon version, CSV schemas, permissions, game auto-detection design
- [x] Window with hotkey capture, fixed or manual length
- [x] Stats, bottleneck detection, system info, checks, report, compare
- [x] Brand and window redesign ([design system](design/frametrace-design/SKILL.md))
- [x] Design audit: WCAG AA contrast, keyboard focus, 125% and 150% display scaling
  ([audit](docs/project/audits/design-audit.md))
- [x] Goal-driven reports: goal picker, game name, in-game settings, follow-up comparisons
- [ ] Check the settings readers on real installs (CS2, an Unreal game, a Unity game)
- [ ] More engine readers (Frostbite, RE Engine, id Tech, Creation Engine)
- [ ] Real captures across DX11 / DX12 / Vulkan / OpenGL to calibrate thresholds
- [x] Skills: a general one with game studies, and a CS2 skill ([skills](skills/README.md))
- [ ] Game skills for DayZ, Forza Horizon 6 and more, from game studies
- [ ] Skills tested with real reports in several AIs
- [x] Opt-in data collection: the [dataset](https://github.com/melle62/frametrace-data), quality
  scoring, community data in the game skills ([docs/data.md](docs/data.md))
- [x] System tweaks with exact restore ([docs](docs/project/system-tweaks.md))
- [ ] Tweak presets, from benchmarks of every tweak
- [ ] Community data on system tweaks
- [ ] Packaged `.exe` release

## Design

Frametrace looks like a bench instrument: warm graphite panels, one yellow trace, cyan for the
GPU, magenta for the CPU, IBM Plex Sans for words and IBM Plex Mono for every number. Yellow
marks only the trace, the one primary button, keyboard focus and the selected row; everything
else that shows a state is neutral. Text meets WCAG AA contrast in dark and light. The design
system lives in [design/frametrace-design](design/frametrace-design/SKILL.md), generated with the
[hue](https://github.com/dominikmartn/hue) skill from one `design-model.yaml`, and the window's
colours and spacing are tested against that model. Open `preview.html`,
`component-library.html`, `landing-page.html` or `app-screen.html` there to see it in both modes.
The [design audit](docs/project/audits/design-audit.md) records how the window was checked
against it.

## Contributing

The most valuable contributions don't need any Python:

- **Your captures:** turn on sharing in the window and benchmark the way the skills describe
  (a repeatable scene, two baseline runs, then one setting at a time). Trusted contributors'
  runs go straight into the game skills.
- **Probe results** from games and APIs we haven't covered yet
- **Game skills:** study a game with the general skill (settings map, a repeatable scene,
  measured costs) and send the skill it drafts

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Support

Frametrace is free and MIT-licensed. If it saved you time, you can
[sponsor the project](https://github.com/sponsors/melle62).

## License

[MIT](LICENSE). PresentMon is © Intel Corporation, MIT-licensed. See
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
