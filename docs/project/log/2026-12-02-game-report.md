# Runs in one game session, and the game's own report with each run

- Why: the CS2 benchmark map's version 2 repeats itself in one CS2 session (it reloads at its
  end marker), and CS2 prints its VProf report each time the map unloads (checked on the dev PC
  2026-12-02: a report on `disconnect` and on a reload, none on quit; `vprof_reset` is refused for
  Workshop maps, so the report covers the map from load to reload). Melvin wants Frametrace to
  keep that report with each run and compare it with PresentMon. Analysing a run between runs
  would take CPU time from the next run, so recordings must stop at once and be analysed later.
- Changed: `capture.Recorder.halt()` stops PresentMon and keeps the recording (state `halted`);
  `stop(window, game_report)` analyses a halted or running one; `cancel()` handles halted.
  `extension.Capture.stop()` and `finish(window, game_report=None)`. `capture._game_report` keeps
  the extension's report as plain values (strings ≤ 80 characters, finite numbers, at most 64
  `timings` rows with a `name`) and adds `span_s` and `presentmon` (frames, average and P1 over
  the report's seconds, and `covers_span`). `result.json` gains `game_report` (optional);
  `report.md` shows it next to PresentMon with the game's eight largest timings. Shared like the
  rest: PRIVACY.md and `docs/data.md` say so; a test checks it's kept and scrubbed.
- Checked: tests for two runs stopped then analysed with reports, the cleaning, a span the
  recording doesn't cover, and sharing; `pytest` and `ruff check .` on Python 3.13 and 3.10. On
  Windows: no.
- Open: melle62/frametrace-cs2-auto runs the version 2 map's repeats in one launch and passes
  each run's VProf report. Ready for Melvin.
