# Host.focus: bring the game's window to the front (#57)

- Why: Melvin, 2026-12-02: with Auto CS2 Benchmark he has to click into CS2 after every launch,
  or the run is thrown away (CS2 slows itself to about 40 FPS in the background). The settings
  queue launches CS2 for every run, so it can't be left alone. Windows lets only the program in
  front hand focus on, and CS2 is started by Steam, so it opens behind the window you were in.
- Changed: `process.top_level_windows()` (EnumWindows: hwnd, pid, visible, owned, front to
  back), `process.main_window(pids, windows)` (the first visible window without an owner),
  `process.bring_to_front(pids)` (restore if minimized, then BringWindowToTop and
  SetForegroundWindow while this thread shares input state with the window in front,
  `AttachThreadInput`; true when it's in front afterwards). `extension.Host.focus(name)`.
  No key press or message goes to the game. `docs/extensions.md`: the host table, and the rules'
  allowed list now names bringing the game's window to the front. AGENTS.md section 2.
- Checked: `tests/test_extension.py`: the window choice (another program's, hidden, owned and
  later windows passed over), nothing off Windows, `Host.focus` asks for the running process's
  windows; on Windows (CI's windows-latest) another process's Tk window is listed and activating
  it either works (it's then the foreground window) or says it didn't. `pytest`, `ruff check .`
  on Linux. On Windows: CI only.
- Open: the real check is a launch on the dev PC with melle62/frametrace-cs2-auto#8 (0.4.1),
  which calls `focus` at the map's ready marker. Ready for Melvin.
