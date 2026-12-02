# Run an extension from its game's page in the window

- Why: Melvin, 2026-12-02: start Auto CS2 Benchmark's runs in the Frametrace window and get the
  results there, from CS2's profile page (his choice over a Market button or both).
- Changed: `extension.Manifest.options` (optional): the fields the window asks before a run,
  checked when the manifest is read (`int`, `choice`, `text`, `flag`); `extension.argv_for()`
  turns the fields into the arguments `run(host, argv)` gets. `Host(stopping=)` and
  `run(..., stopping=)`: the window's Stop sets that event. In the window
  (`App(extensions_root=)`): `extensions_for(heading)` (installed extensions whose `games`
  include the heading's process), `_ext_panel()` on a game's profile page (name, version,
  purpose, "Touches: <access>", the options and Start; while it runs a lamp and word, the
  arguments, Stop, and its last 14 lines in a well; then Close and where its runs are),
  `start_extension()` (a thread, lines back as `ext_line` events, `ext_done` at the end),
  `stop_extension()`, the status bar's "Auto" state, the window's own capture waiting while it
  runs, and closing the window asking first, then stopping the run and closing when it has
  stopped. Option values are remembered in settings (`ext_options`). `docs/extensions.md`: "In
  the window" and `options`.
- Checked: `argv_for`, the manifest checks, a window test that runs a fake extension from a
  game's page with the options set (and not another game's extension), and one that stops a run
  by closing the window. Screenshots under Xvfb (idle, running, stopped). `pytest` with Tk on
  Python 3.13 and on 3.10, `ruff check .`. On Windows: no.
- Open: Auto CS2 Benchmark's manifest declares its options (frametrace-cs2-auto PR); the Market
  page (next PR). Stacked on PR #53 (the live rail). Ready for Melvin.
