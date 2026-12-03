# Windows stays awake while an extension runs (#64)

- Why: Melvin, 2026-12-03 21:48, after a 33-run plan (65 min, done while he was at the PC):
  "then i will run a longer one whilst im at work". The dev PC is on the Balanced power plan;
  if Windows sleeps or turns the display off for idleness mid-plan, CS2 stops drawing or the run
  fails, and the day's plan stops.
- Changed: `process.keep_awake()`: a context manager that calls `SetThreadExecutionState`
  (`ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED`) and lets go with `ES_CONTINUOUS`
  when it closes; nothing off Windows. `extension.run()` holds it around the extension's
  `run(host, argv)`, so both the window and `python -m frametrace ext run` keep the PC awake for
  the length of a run, also when it's stopped or fails. `docs/extensions.md`, AGENTS.md section
  2.
- Not covered: a screen saver or a lock on idle (Windows doesn't let a program stop those); they
  take the game's window out of the front, and Auto CS2 Benchmark throws such runs away.
- Checked: `tests/test_extension.py` (on while the extension runs, let go after, also after a
  Stop; nothing off Windows). `pytest`, `ruff check .`. On Windows: no.
- Not checked on Windows: that the PC doesn't sleep through a plan longer than its sleep timer,
  and the display stays on.
