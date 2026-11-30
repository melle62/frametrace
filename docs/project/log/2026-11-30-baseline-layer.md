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
