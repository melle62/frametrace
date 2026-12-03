# An extension's options as a planner: groups, tables, several values, a preview (#63)

- Why: Melvin, 2026-12-03 18:26: "more control in how the runs are planned" in Auto CS2
  Benchmark: a Capture planner where he picks the settings, their test values and the
  baseline's, the order, restarts or map reloads, a warm-up run. He chose a plan panel on CS2's
  page (each setting a value list, the plan and its time before Start) over a step list or a
  plan typed as text. Twenty-two fields per settings list don't fit a row of checkboxes.
- Changed: `frametrace/extension.py`: any option may have a `group`; options with `row` and
  `column` make their group a table; kind `multi` picks several of its choices (`--aa 2,4`);
  `preview(inst, argv)` calls an extension's optional `preview(look, argv)` with a `Lookups`
  (`steam_root`, `steam_app_dir`, also Host's base class), keeping the module per version;
  `load()` drops the extension's old submodules first, so an update in the Market never runs
  stale code. `frametrace/gui.py`: `_ext_options` draws groups as grids or tables
  (`_ext_table`, columns lined up), choices of more than three or in a table as list fields,
  `multi` as a list field whose menu ticks values (`_ext_multi`, open again after each tick),
  and the preview in a well with Start beside it, redrawn 200 ms after a change
  (`EXT_PREVIEW_MS`, `refresh_ext_preview`). `docs/extensions.md` (options, "A preview of the
  run"), `components.md` section 52 (the extension panel), AGENTS.md section 2.
- Checked: `tests/test_extension.py` (preview: none, lines, a Lookups, cut to 12 lines; an
  updated extension and its submodules load afresh, which fails without the fix),
  `tests/test_extension_window.py` (manifest checks for group, row/column and multi; argv for
  multi; the planner panel: grid, segmented, table rows and columns, ticking two values,
  picking a baseline, the preview redrawn and a failing one; Start stays in the row without a
  preview). `pytest` with Tk (Linux, Xvfb): 327 pass, 8 skip; Python 3.10: 294 pass, 41 skip;
  `ruff check .`. The panel looked at under Xvfb in dark and light, with Auto CS2 Benchmark
  0.5.0 and the dev PC's `cs2_video.txt`. On Windows: no.
- Review (Claude's PR task, 2026-12-03): the mouse wheel over a list field in the panel changed
  its value as the page scrolled past (Tk's own combobox binding); the panel's list and number
  fields now pass the wheel to the page (`_wheel_scrolls_page`), with a test that fails
  without it. `preview()`'s docstring said "its own thread"; it runs on the window's thread.
- CI on Windows (Python 3.13) hung in `pytest` for an hour: the planner test ticks the checklist
  from code, and the menu then posted itself again; on Windows posting a menu waits until it
  closes. The menu now opens again only after a tick in a menu the user opened
  (`_ext_multi`), so a tick from code never posts it.
- Not checked on Windows: the panel at 100%, 125% and 150%; the checklist menu reopening after
  a tick (Tk menus on Windows), and closing with a click outside or Esc; the wheel over a list
  field scrolling the page (`<MouseWheel>`; Linux's `<Button-4>`/`<Button-5>` are tested).
- Open: Auto CS2 Benchmark 0.5.0 (frametrace-cs2-auto) uses all of it; an older Frametrace
  refuses its manifest, so merge this first. Ready for Melvin.
