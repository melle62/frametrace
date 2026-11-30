# Baselines in the captures tree; a Summary page that reads top to bottom (#28)

- Why: Melvin's request. Bind a session's runs and bundles to a baseline, so each one is named
  after the settings it changed from that baseline and compared against it; a new layer in the
  rail (game or group / baseline / run or bundle), subtle layer coding, and a Summary page that
  reads more fluidly while keeping the instrument style. Done with the frametrace-design skill
  and a hue remix of it (model first, then the references, then `validate.mjs`).
- Changed: `feed.py` (`Layer`, `baseline_of`, `bind_layers`: bound rows named after and measured
  against their baseline, the rest after the free row before them; `Heading.items`,
  `Heading.layers`; the profile's tested changes use each row's `before`). `gui.py` (the rail as a
  four-layer tree: shelf rules between headings, GROUP on user groups, a baseline layer as a
  recessed `surface1` well with a REF swatch and `ref_line` guide; Make baseline, Measure against ▸,
  Release the baseline, drops on a baseline's header; `compare_keys`: one bound row compares against
  its baseline; `_repoint` keeps a layer bound when its named run leaves, also on delete; the
  Summary: verdict + split bar with busy times, readouts under FRAME RATE / LATENCY, Runs as a
  full-width table with a status column, the scope with a hitches line, compact checks, no Details
  panel; 16 px between sections on Compare and the profile). `summary.py` (`split_legend`,
  `trace_notes`, `readout_groups`, tested; `details` removed with the panel), `theme.py`
  (`ref_line`), `tools/aggregate.py` (`baseline_pairs`, IDs through `share.capture_id`),
  `tools/window_shots.py` (the demo group is a baseline session; shots `baseline-compare`,
  `drag-baseline`, `baseline-folded`). Design system: `design-model.yaml` (`ref_line`,
  `summary_view`, `baseline_layer`, tree), `tokens.md`, `platform-mapping.md`, `components.md`
  (sections 27, 30, 33, 38, 45, new 48 and 49), `SKILL.md` 2.5, `app-screen.html`. PRIVACY.md and
  docs/data.md: `user.baseline` is shared and paired. README: baselines.
- Checked: `pytest` 157 pass, 10 skip (with `xvfb-run`: 166 pass, 1 skip); `ruff check .` clean;
  hue `validate.mjs` PASS; `tools/window_shots.py shots` looked at in dark and light. On
  Windows: no.
- Open: the Windows list in the PR (dragging onto a baseline header with a real mouse, the well
  and guides at 100/125/150%, light mode); the account frametrace-design skill's quick reference
  after merge.
- Follow-up (Melvin, after trying it on Windows): a click on a baseline's header now opens the
  baseline's page instead of selecting the baseline run. `feed.layer_summary`, `layer_verdict`
  and `layer_text` rank every bound row against the baseline for the goal (Average, 1% low and
  the goal's own metric, the change with a diverging bar and a lamp, and what each changed from
  the baseline); `gui.render_layer`/`fill_layer` show it, with Copy baseline. The header's menu
  gained "Measure the rest of <heading> against it", for a group that is one session. Shot
  `baseline-page`; components.md section 50, design-model `baseline_page`. `pytest` 159 pass,
  11 skip (with `xvfb-run`: 169 pass, 1 skip).
- Design audit (Melvin: "You can control my pc and do a full design audit on the app"): Claude
  went through every view of the running app on the dev PC (dark, 1440p, 100%, narrow and wide
  windows) and fixed what it found. Menus: `gui.Menu.dim` gives disabled entries `--text4`
  before a menu opens (Windows drew them like enabled ones until hovered). The benchmark
  combobox: no selection highlight after a pick (`theme._settle`). The scope: every hitch is
  still marked, but above 20 as a rug of short ticks on the top edge; only the worst 20 get a
  tick to their value, dimmed, the worst one full CH1, with a caret when off the screen
  (`instruments.HITCH_TICKS`); the channel chips keep their room and the scale steps aside when
  it doesn't fit. The baseline header's "Measure the rest" counts only rows on the baseline's
  benchmark, display and length (`feed.comparable`). Compare: the delta bars stretch with the
  panel, the A/B chips wrap a long name beside the value and cut the time line before
  `avg FPS`. The Report tab's text is at most 920 px wide with its scrollbar beside it. The tab
  hint shows only when it fits whole; the split bar's legend stacks when its row doesn't fit.
  The baseline page: a one-line-a-row grid from 720 px of page (the name takes what's left, the
  bar stretches), two lines a row below that. Shots `baseline-page-narrow`, `summary-narrow`;
  components.md sections 7, 13, 16, 28, 30, 32, 33 and 50, design-model `scope.hitches` and
  `baseline_page.narrow`. Tests: menu dimming, the hitch rug, the benchmark filter. `pytest` 159
  pass, 12 skip (with `xvfb-run`: 170 pass, 1 skip); hue `validate.mjs` PASS. Not checkable from
  the session: light mode by eye (the HDR screen capture washes it out) and 125%/150% scaling.
- Baseline page on a wide window (Melvin's screenshot, 2000 px page, Dust Benchmark session):
  each row laid out its own columns, so a row with a long change line pushed its numbers
  right, and the bar spread over half the screen. The table is now one grid with its header:
  every column lines up; SETUP and the bar share the spare width, the bar a third of it at
  64-320 px. The wide layout starts at 720 px of page plus 84 px for each metric column past
  two (`App._layer_wide`). The window test now checks that each number column lines up at
  1600 and 1000 px with a long label in the table (it fails on the old layout).
