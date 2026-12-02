# Host.foreground(): which program is in front

- Why: the third Auto CS2 Benchmark session on the dev PC (2026-12-02) saved a 40.6 FPS run
  next to four at 614-634 FPS. CS2 wasn't the active window during that run, and CS2 slows
  itself down in the background, so the run measured nothing useful. The extension had no way
  to see that.
- Changed: `Host.foreground()` gives the image name of the program whose window is in front
  (`cs2.exe`), or `None` when it can't be told (no foreground window, a protected process, not
  Windows). It reads `process.get_foreground_process`, the same call a capture's
  `capture.foreground` comes from. Additive: API version stays 1, and an extension can check
  for the method with `getattr` to run on an older core. Listed in `docs/extensions.md`.
- Checked: a test for the name, a missing window and a protected process; `pytest` and
  `ruff check .` on Python 3.13 and 3.10. On Windows: no.
- Open: melle62/frametrace-cs2-auto uses it to throw away a run whose game left the front and
  run another. Ready for Melvin.
