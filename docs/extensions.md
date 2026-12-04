# Extensions

An extension runs Frametrace for one purpose: Auto CS2 Benchmark launches CS2 on the Frametrace
benchmark map and records every run on its own. Each extension lives in its own repo. Frametrace
gives it a small API (`frametrace/extension.py`) and nothing else, so what an extension can do
is that API, and its manifest says in one line which parts it uses.

Install one from the window's **Market** page (the top bar, next to System tweaks): the
official ones are reviewed and checked against a list of file hashes, and any other GitHub repo
installs after a warning. The command line does the same from a clone.

## Install and run

```powershell
git clone https://github.com/melle62/frametrace-cs2-auto
python -m frametrace ext install frametrace-cs2-auto
python -m frametrace ext list
python -m frametrace ext run cs2-auto --help
python -m frametrace ext run cs2-auto --runs 5
python -m frametrace ext remove cs2-auto
```

Installed extensions live in `%APPDATA%\Frametrace\extensions\<id>`, their state in
`%APPDATA%\Frametrace\extension-data\<id>`. Install copies the folder without `.git`. Remove
puts back any file the extension left changed, then deletes both folders. Ctrl+C stops a run:
the extension discards the run in progress and closes the game, and Frametrace puts back every
file it changed. When a run ends any other way (the extension returns or fails), Frametrace also
stops any recording the extension left going, without saving it, so PresentMon never outlives
the run. While a run lasts, Windows doesn't sleep or turn the display off for idleness
(`process.keep_awake`), so a plan can run for a day unattended; a screen saver or a lock on idle
still comes, and takes the game's window out of the front.

Runs land in the captures folder like any other, and the window lists them: it looks at the
folder every 2 s (`capture.captures_signature`) and shows new runs, and changed ones (a label, a
bundle), without moving the selection. Each run's `result.json` names the extension
(`capture.extension`); `report.md` lists the scene's sections.

## In the window

An installed extension shows on the profile page of each game it lists in `games` (click the
game's heading in the captures list): its name, version, purpose and what it touches, its
`options`, and **Start**. The run goes on a thread of its own, its `say()` lines appear under it
as they come, the status bar says it's running wherever you are in the window, and **Stop** sets
the `stopping` event the host checks (`check()`, `sleep()`, `tail()` raise `Stopped`), so the
extension closes the game and Frametrace puts its files back, as with Ctrl+C. The window's own
capture waits while it runs, and closing the window asks first, then stops the run before it
closes. Its runs show in the captures list as they're saved.

`options` turns the window's fields into the arguments `run(host, argv)` gets
(`extension.argv_for`). Each is an object:

| Key | |
|---|---|
| `arg` | the command-line option, `--runs` |
| `label` | the field's name in the window |
| `kind` | `int` (a number box; `min`, `max`), `choice` (one of `choices`: `[{"label": "Rounds", "value": "rounds"}, {"label": "Yours", "value": null}]`, null leaves the option out), `multi` (any number of `choices`, joined with commas: `--aa 2,4`; values are words without commas, the default a list of them, nothing picked leaves it out), `text` (left out when empty) or `flag` (a checkbox; on adds `arg`) |
| `default` | used until the user sets the field; the window remembers what they set |
| `help` | a flag's text beside its checkbox, in place of its `label` |
| `group` | a heading: the options that share it sit under it, below the row |
| `row`, `column` | in a group, both: the group becomes a table, one row per `row` (a setting, say), one column per `column` (its baseline, its test values), each option in its cell |
| `add` | on a `choice`: a list the user adds to (below). `{"label": "Add map", "title": "Add a Workshop map", "prompt": "…"}`, each text optional |

Options without a group sit in one row, with Start at its right end, so keep them to a few;
flags without a group go in a grid under it. Each group follows under its heading: a grid of
fields, as many columns as the panel's width fits, or a table. A `choice` with up to three
choices is a segmented control outside a table and a list otherwise; a `multi` is a list field
whose menu ticks values, open again after each tick.

```json
"options": [
  {"arg": "--label", "label": "Name", "kind": "text"},
  {"arg": "--runs", "label": "Runs per setup", "kind": "int", "default": 3, "min": 1, "max": 30,
   "group": "Capture planner"},
  {"arg": "--aa-base", "label": "Anti-aliasing baseline", "kind": "choice", "group": "Settings",
   "row": "Anti-aliasing", "column": "Baseline",
   "choices": [{"label": "Yours", "value": null}, {"label": "2X MSAA", "value": "2"}]},
  {"arg": "--aa", "label": "Anti-aliasing tests", "kind": "multi", "group": "Settings",
   "row": "Anti-aliasing", "column": "Test values",
   "choices": [{"label": "2X MSAA", "value": "2"}, {"label": "4X MSAA", "value": "4"}]}
]
```

### A list the user adds to

A `choice` with `add` is a list field with an **Add** button beside it (its `label`). Add opens
a small dialog with one line of text (its `title` and `prompt`), and the extension's optional
`add_choice(look, arg, text)` turns that text into a choice: it returns
`{"label": "de_dust2 (3240880604)", "value": "3240880604:de_dust2"}`, or a string that says
what's wrong, which the dialog shows above the prompt while it asks again with the text kept.
Without `add_choice` the text is both label and value. Like `preview`, it runs on the window's
thread and may look things up (`look`), never change anything.

The user's choices are kept in the window's `settings.json` (`ext_choices`, by extension and
option) and listed after the manifest's own; the new one is picked. A label already in the
list for another value is refused in the dialog (`extension.with_choice`). While one of them is
picked, **Remove** sits next to Add and takes it out of the list (the option goes back to its
default). A value no longer in the list (removed since) runs as the default
(`extension.argv_for(options, values, added)`). The command line takes any value, as before:
`ext run cs2-auto --map 3240880604:de_dust2`.

```json
{"arg": "--map", "label": "Map", "kind": "choice", "default": "frametrace",
 "choices": [{"label": "Frametrace Mirage", "value": "frametrace"}],
 "add": {"label": "Add map", "title": "Add a Workshop map",
         "prompt": "The map's Workshop ID and its name, like `3240880604 de_dust2`."}}
```

### A preview of the run

An extension may also have `preview(look, argv) -> list[str]`: what it would do with the
arguments the fields make (a plan, its order, how long it takes). The window shows the lines in
a box under the options, with Start beside it, and draws them again 200 ms after a field
changes (`extension.preview`; at most 12 lines of 300 characters). `look` is an
`extension.Lookups` (`steam_root()`, `steam_app_dir(appid)`): it finds and reads files, and
must never change anything. It runs on the window's thread, so keep it quick. An error shows as
`Preview failed: …` in the box. The window keeps the module for previews and loads it again,
submodules too, when the extension's version or `__init__.py` changes, as `run` loads it fresh
each time.

## The Market

The Market page lists the official extensions from `index.json` in
[melle62/frametrace-market](https://github.com/melle62/frametrace-market), read on a thread when
the page first opens (`market.fetch_index`). Each card shows the name, version, games, purpose,
what it touches, a lamp and its button:

| State | Lamp and word | Button |
|---|---|---|
| not installed | idle, Not installed | Install |
| an older version installed | warn, Update: v… installed | Update |
| the listed files installed | ok, Installed | Remove |
| the same id, other files (installed from a clone, or edited since) | warn, Not the reviewed copy | Reinstall, Remove |

Install (`market.install_listing`) downloads `https://github.com/<repo>/archive/<ref>.zip` (the
commit the index names), refuses a zip over 20 MB or 500 files or with a path that leaves its
folder, checks that the files' content hash equals the index's `sha256` and that the manifest's
`id` is the entry's, then installs it as `ext install` does. Anything else stops the install and
says why on the page. Remove asks first. Extensions installed but not in the list sit under
"Installed from elsewhere", Not reviewed.

**Add custom extension** takes a GitHub address (`https://github.com/owner/repo`,
`.../tree/<branch>` or `owner/repo`; no branch means the default one), downloads it with the
same checks and shows its manifest (name, version, purpose, what it says it touches) and a
warning that nobody reviewed it and that it runs with your Windows account's rights. **Install
anyway** installs it; Cancel deletes the download. Nothing an extension contains runs until you
start it.

### Getting listed

An extension is listed through a PR to `melle62/frametrace-market` that adds or updates its
entry; Melvin reviews it against the rules below and merges it.

```json
{"version": 1, "extensions": [
  {"id": "cs2-auto", "name": "Auto CS2 Benchmark", "repo": "melle62/frametrace-cs2-auto",
   "ref": "<full commit SHA>", "version": "0.3.2", "sha256": "<content hash>",
   "games": ["cs2.exe"], "purpose": "...", "access": "..."}
]}
```

`ref` is a commit, never a branch, so what was reviewed is what installs. `sha256` is the
content hash of a clone checked out at that commit:

```powershell
git -C frametrace-cs2-auto checkout <ref>
python -m frametrace ext hash frametrace-cs2-auto
```

The content hash (`extension.content_hash`) covers what `ext install` copies: every file's path
and SHA-256, leaving out `.git`, `__pycache__` and `*.pyc`, with CRLF line ends read as LF, so
it doesn't depend on how GitHub zips the repo or on Git's line ends on Windows. The repo must be
public: the window downloads it without signing in. `name`, `version`, `games`, `purpose` and `access` repeat the manifest at that
commit; the Market shows them before anything is downloaded.

## What an extension is

A folder with two files at least:

- `frametrace-extension.json`, the manifest:

  | Field | |
  |---|---|
  | `id` | 2-40 of a-z, 0-9 and `-`; the install folder's name |
  | `name`, `version` | shown in `ext list` |
  | `purpose` | one line: what it's for |
  | `access` | one line: what it touches, for example "launches CS2 through Steam with launch options, reads console.log, closes the game window; never touches the game process". Shown before install, checked in review; it doubles as the anti-cheat label |
  | `games` | process names it's for (`["cs2.exe"]`), empty for any game |
  | `author`, `repo` | |
  | `license` | empty while extensions are free |
  | `min_frametrace` | the oldest Frametrace it runs on |
  | `api` | the extension API version it was written for (now 1) |
  | `options` | what the window asks before a run (below); optional |

- `__init__.py` with `run(host, argv) -> int`. `argv` is what followed `ext run <id>`; the
  return value is the exit code. Other modules of the extension import relatively
  (`from . import markers`).

An extension imports nothing from Frametrace except `frametrace.extension` (for `Window`,
`Section`, `Stopped`, `ExtensionError` and the types). Everything else goes through the host;
when the host can't do something (PresentMon can't record, a capture's analysis fails), it
raises `ExtensionError` with a message for the user.

## The host (API version 1)

| | |
|---|---|
| `say(text)` | a progress line (the console now, the window later) |
| `stopping`, `check()`, `sleep(s)` | the user's stop: `check()` and `sleep()` raise `Stopped` |
| `clock()` | now on the capture clock (the performance counter PresentMon stamps frames with) |
| `running(name)`, `wait_for(name, timeout, running=True)` | process ids by image name; wait until it runs or is gone |
| `close(name, timeout)` | close it as its window's close button does (`taskkill` without `/F`) and wait until it's gone; never a forced kill |
| `foreground()` | the image name of the program whose window is in front (`cs2.exe`), or `None` when it can't be told. Many games slow down in the background (CS2 to about 40 FPS), so a run checks its game stays in front |
| `focus(name)` | bring a running program's window to the front, as a click on it in the taskbar does (restored if minimized); `True` when it's in front afterwards. A game Steam starts opens behind the window you were in, because Windows lets only the program in front hand focus on; the host shares input state with that window for the length of the call (`AttachThreadInput`). No key press or message goes to the game |
| `steam_root()`, `steam_app_dir(appid)` | Steam's folder; where a game is installed (any of Steam's libraries) |
| `steam_launch(appid, args)` | `steam.exe -applaunch <appid> <args>`: launch options for this start only, the user's own still apply |
| `backup(path)` | keep a copy before changing a file. Every backed-up file is put back when the run ends, and before the next run starts if this one never ended (a crash, a power cut). A file that didn't exist is removed again |
| `edit_keyvalues(path, changes)` | set keys in a Valve KeyValues file (a Source 2 video config, such as `cs2_video.txt`) in place, keeping its layout. The file must be backed up first, and its game closed |
| `restore()` | put the backed-up files back now |
| `tail(path)` | follow a log from its current end: `next_line(timeout)` gives each new line with the time it was read on the capture clock. It follows the file when the game truncates or recreates it, and opens it only to read, so the game can always write |
| `capture(process, benchmark)` | a marked recording (below) |
| `bundle(folders, label)` | put runs in one bundle, as dragging them together does; its id is the oldest run's folder name |
| `save_user(folders, **fields)` | set `label`, `bundle`, `benchmark`, `baseline` or `group` on saved runs |
| `goal()` | the goal the window is set to; each run's report asks for it |

### Marked recordings

`capture(process, benchmark)` returns a recording that the extension starts when its scene is
about to begin and finishes with a `Window`: the start and end of the measured part, and its
sections, as `clock()` times.

```python
cap = host.capture("cs2.exe", benchmark="Frametrace Mirage v1")
cap.start()                      # PresentMon starts; give it a few seconds before the scene
...                              # note host.clock() (or a log line's .t) at each mark
folder, result = cap.finish(Window(start, end, [Section("1", "long_sightlines", s1, e1), ...]))
cap.discard()                    # instead of finish(): a run that went wrong leaves nothing
```

Several runs in one game session: `cap.stop()` ends a recording as its run ends (PresentMon
stops and writes its file, which is quick), so the next run's recording can start at once, and
`finish()` analyzes the stopped ones after the game has closed. The analysis takes seconds of CPU
time; done between runs it would land in the next run's measurement.

`finish(window, game_report=...)` also saves the game's own report on the run, when the game
prints one (CS2's VProf summary, say), as `result.json` `game_report`: what the extension read,
kept as plain values (short strings and numbers, `timings` as a list of rows with a `name`, at
most 64), plus `span_s` (where the seconds it covers sit in the CSV) and `presentmon`:
PresentMon's `frames`, `avg_fps` and `p1_fps` over those same seconds, and `covers_span` (false
when the recording started late or ended early). Give the report's seconds as `span`, in
`clock()` times. `report.md` shows both side by side, with the game's largest timings.

```python
cap.finish(window, game_report={"source": "CS2 VProf", "span": [vprof_start, report_t],
           "avg_fps": 657.2, "p1_fps": 210.9, "frames": 81782,
           "timings": [{"name": "FrameTotal", "avg_ms": 1.52, "p99_ms": 4.74}, ...]})
```

A marked recording runs PresentMon with `--qpc_time`, so every frame carries the performance
counter, and a mark lines up with the frames to well under a millisecond (a log line is
stamped when Frametrace reads it, within 10 ms of the game writing it, if the game flushes its
log). Starting PresentMon itself takes 100 ms or more, so cutting by start and stop alone
wouldn't be repeatable. When it finishes, Frametrace:

- rewrites the CSV's counter columns to milliseconds from the first frame (`TimeInQPC` →
  `TimeInMs`, `CPUStartQPC` → `CPUStartTimeInMs`), so the saved CSV reads like any other;
- measures the sections, joined end to end: what lies between two sections (the benchmark
  map's camera cuts and their loading hitches) is left out, as the scene intends. A window
  without sections is measured whole. Nothing is skipped at the start: the marks are exact.
  Sections may not overlap or lie outside the window;
- saves the run as usual (`result.json`, `report.md`, `trace.json`), and adds
  `capture.window_s` (where the window sits in the CSV, seconds from its first frame),
  `capture.measured_s` (the sections' total length), `capture.extension`
  (`"<id> <version>"`) and `sections`: per section its `id`, `name`, `start_s` and `end_s`
  (from the window's start), `frames`, `avg_fps`, `p1_fps`, `p01_fps`, `low1_avg_fps`,
  `median_ms`, `p99_ms`, `max_ms`, `spikes`, `spike_time_pct`, `gpu_pct` and `cpu_pct`.

It records in its own ETW session (`Frametrace-extension`), so the window's hotkey can't stop it.

## Rules

- **Never touch the game process:** no DLL injection, overlays, hooks or memory reads. Allowed:
  PresentMon (ETW), launch options, config files written while the game is closed, Workshop
  maps, reading the game's logs, Game State Integration, bringing the game's window to the front
  (`focus`), closing the window.
- **Never change a setting the user didn't ask for, and put back what you change:** back up
  every file before you change it.
- **No synthetic key presses** and no console commands sent into a running game.
- Stdlib only, Python 3.10, like Frametrace.
- Game knowledge stays in the extension. Frametrace's core stays game-agnostic: anything an
  extension needs that isn't game-specific belongs in this API, through a PR here.
