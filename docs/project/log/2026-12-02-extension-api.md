# Extension API: add-ons in their own repos, marked recordings cut to the scene

- Why: Melvin's request, once the Frametrace CS2 benchmark map was done: "now we need to prepare
  the integrations to the frametrace software". His choices: a small generic API in the core
  with the CS2 runner in its own repo (hard rule 1), the map from the Workshop, standalone
  before the tweak queue, the map's release build for the first runs.
- Changed: `frametrace/extension.py` (new): manifest (`frametrace-extension.json`), install /
  list / remove / load, `run(host, argv)`, and the Host, API version 1: processes (`running`,
  `wait_for`, `close` without `/F`), Steam (`steam_root`, `steam_app_dir`, `steam_launch`),
  files (`backup`, `edit_keyvalues`, `restore`, with a journal that puts files back on the next
  run after a crash), logs (`tail`: new lines stamped on the capture clock, following truncation
  and recreation), captures (`capture(process, benchmark)` → `start`, `finish(Window)`,
  `discard`), runs (`bundle`, `save_user`), progress (`say`, `stopping`, `sleep`, `check`).
  `frametrace/clock.py` (new): the performance counter PresentMon stamps frames with.
  `capture.py`: `CaptureSettings.marked`/`origin`, `Section`, `Window`, `Recorder(session_name=)`,
  `stop(window)`, `cancel()`; a marked recording runs PresentMon with `--qpc_time`, its CSV is
  rewritten to milliseconds as it's saved, and only its sections are measured, joined end to
  end (`_cut`); `result.json` gains `capture.window_s`, `capture.measured_s`,
  `capture.extension` and `sections` (optional fields). `columns.qpc_to_ms`,
  `analyze.section_stats`, `game.edit_keyvalues`, `game.steam_app_dir`. `__main__.py`:
  `ext list|install|remove|run`. Docs: `docs/extensions.md` (new), AGENTS.md (state, rule 1,
  commands, code map, task queue), PRIVACY.md and `docs/data.md` (the new shared fields).
- The first extension, Auto CS2 Benchmark, is in its own repo (`melle62/frametrace-cs2-auto`):
  launch with `-condebug +map_workshop <id>`, start recording at the map's new `ready` marker
  (14 s before `start`), cut at `start`/`end` with the four sections, close CS2, bundle the
  runs, print the spread per run and per section.
- Review (Frametrace PRs task, 2026-12-02): `run()` now stops a recording the extension left
  going when it returns or fails (`Host.discard_open`): PresentMon runs without a console, so
  Ctrl+C never reached it, and the partial capture folder stayed. A manifest whose `api` isn't
  a number now says so instead of raising ValueError. Two tests.
- Checked: `pytest` 189 pass, 15 skip (Linux, Python 3.13); `tests/test_extension.py` and
  `tests/test_analysis_report.py` on Python 3.10; `ruff check .` clean. A fake PresentMon that
  writes `--qpc_time` columns proves the cut to a 1.0 s window and two sections. The extension's
  9 tests run its loop against a fake CS2 writing a real console.log. On Windows: no.
- Open: Windows checks (a marked recording on real PresentMon 2.6.0, `ext install`/`run`), and
  the first runs on the Workshop map (the extension README's list). A window UI ("Run auto
  benchmark" on CS2's profile) after the tweak branches merge (`gui.py`); the Market page;
  settings A/B in the extension.
