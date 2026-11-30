# Design audit, stages 1 to 5: findings, then the fixes (PR #33)

- Why: Melvin asked for a five-stage design audit against hue (github.com/dominikmartn/hue)
  and the Frametrace design rules; stage 1 audits `design/frametrace-design/` itself.
- Changed: added `docs/project/audits/design-audit.md` with the stage 1 findings (50 rows:
  5 P1, 37 P2, 8 P3). No design or app file changed.
- Checked: `node <hue>/scripts/validate.mjs design/frametrace-design` passes (0 ERROR,
  0 WARN); every file:line reference in the table resolves. On Windows: no (nothing to run).
- Open: stages 2 to 5; fixes wait until the audit is done. S1-03 and S1-35 change rules in
  `AGENTS.md` section 6, so they need Melvin's call. S1-01 also affects the app (light-mode
  primary button hover).

## Stage 2: the shipped code against the model

- Why: stage 2 asks whether `frametrace/theme.py`, `gui.py`, `instruments.py`, `feed.py` and
  `summary.py` use what `design-model.yaml` says.
- Changed: a "Stage 2" section in `docs/project/audits/design-audit.md`: the token diff (all 56
  colour values match; type, spacing and radii gaps listed), 14 findings (0 P1, 7 P2, 7 P3),
  where 17 stage 1 findings reach the code, and an inventory of the 176 off-grid padding and gap
  literals. No design or app file changed.
- Checked: the model parsed and resolved against `theme.py`; an AST scan of the four files
  plus reading each hit in context; buttons and fields measured with Tk 8.6 under Xvfb with
  the bundled Plex fonts; all 233 file:line references and 176 inventory lines resolve. On
  Windows: no (sizes at 125% and 150% are read from the code, not measured).
- Open: S1-01 to S1-04 are live in the window (contrast). S2-01 (spacing outside `theme.py`)
  waits on S1-14. Stage 1's S1-01 named Copy report as a primary button; it is secondary
  (`frametrace/gui.py:694`), so S1-01 reaches Start capture and the text dialog's Save.

## Stage 3: component tear-down

- Why: stage 3 follows hue's Phase 2 (Component Inventory, Tear-Down Sheets, Derived Design):
  every component the window ships, `components.md` against what `gui.py` and
  `instruments.py` draw.
- Changed: a "Stage 3" section in `docs/project/audits/design-audit.md`: an inventory, 32
  tear-down sheets (250 properties and states: 161 match, 76 don't, 13 the spec doesn't
  cover), 9 Derived Designs for parts no section describes, and 28 findings (1 P1, 4 P2,
  23 P3). No design or app file changed.
- Checked: every widget class and drawing function read against its section; sizes measured
  with Tk 8.6 under Xvfb at 96 DPI with the bundled Plex fonts; all 799 file:line references
  resolve. On Windows: no (sizes by the fonts may differ by 1 px).
- Open: S3-01 (the copy note's lamp shows success for failures) and the four P2s (the lit
  "Analyzing" button, the hotkey error as orange text, controls the keyboard can't reach,
  dropdown lists in Plex Mono) are user-facing. S3-28 and the Derived Designs are spec updates.

## Stage 4: the window on the dev PC

- Why: stage 4 follows hue's Phase 14 step 2 (screenshot review, four questions, both modes)
  and the design system's squint test, quick validation and extremes, on the dev PC, in light
  mode and at 125% and 150% (dark at 100% was audited earlier the same day).
- Changed: a "Stage 4" section in `docs/project/audits/design-audit.md`: the four questions per
  scale and mode, quick validation and the five extremes, 16 findings (3 P1, 8 P2, 5 P3), and
  one screenshot per finding in `docs/project/audits/shots/`. No design or app file changed.
- Checked: on Windows: yes. Claude on the dev PC through the desktop app; display scale set to
  100%, 125% and 150% in Settings (Tk read 96, 120, 144 DPI) and back to 100%.
  `tools/window_shots.py` unchanged at 100%; every view again with Plex registered at each
  scale (210 shots, 51 looked at); the extremes (72 shots, 17 looked at); the real window on
  Melvin's 76 captures in both modes at each scale (179 grabs, 49 looked at). Colours counted
  against the model in both modes at each scale; every file:line reference resolves.
- Open: S4-01 (`window_shots.py` and the README images render without Plex), S4-02 (the rail
  cuts `1,021.8`) and S4-03 (Compare cuts BETTER/WORSE) first. S4-10 changes the squint rule,
  so it needs Melvin's call. When S4-01 is fixed, `AGENTS.md` section 2's README line and its
  "Light mode by eye and 125%/150% are still open" change with it. The shots and the two
  helper scripts are on the dev PC in `~\frametrace\shots\` (untracked, safe to delete).

## Stage 5: fix and hand over

- Why: Melvin's stage 5: fix every P1 and P2 and every P3 that is a docs line, model first,
  and leave each disagreement where either side could be right to him.
- Changed: `design-model.yaml` first (new tokens `trace_hover`, `trace_pressed`,
  `border_control`, `screen_text`, `hitch`; an `indicator` radius; `sm_plus` spacing; type
  roles; a `platforms.tk` block; component dimensions), then `SKILL.md`, `tokens.md` (with the
  full contrast matrix), `components.md`, `platform-mapping.md` and the four HTML proofs, then
  `theme.py` (`sp()`, `CONTROL`, `list_font`, `font_families`), then the window: contrast
  (S1-01 to S1-05), every padding on the scale (S2-01), hotkeys in Plex Mono, the copy note's
  lamp, the disabled Start capture while analysing, the hotkey error, keyboard focus, narrow
  layouts (header, scope heads, Compare's grid), the rail's value column and units, the work
  area, the dialog's position; `tools/window_shots.py` registers Plex and closes its dialogs.
  `docs/project/audits/design-audit.md` stage 5 marks all 108 findings: 78 fixed, 2 in part,
  22 for Melvin (17 decisions), 6 won't fix (P3 code). `AGENTS.md` sections 2, 4 and 6.
- Checked: hue's `validate.mjs` exits 0; `pytest` 172 pass, 1 skip with `xvfb-run` (162 and 11
  without a display); `ruff check .`; `tools/window_shots.py shots --allow-fallback`, all 70
  shots looked at, plus narrow and 553 px-rail shots; the proofs screenshotted in both modes.
  On Windows: no.
- Open: the 17 decisions; the Windows list in the audit's stage 5; retaking the README images
  on the dev PC.

## Melvin's decisions (PR #33 review)

- Why: Melvin decided the 17 open decisions on PR #33: option 1 for A (the yellow budget),
  O (Compare's legend) and Q (the split bar in the squint test); for the rest, the option the
  window ships, written into the model and references. He also asked for S2-12's test and one
  name for the channel text tokens, and noted that "F1 25" got a mono F1.
- Changed: `design-model.yaml` first (a yellow rule; `ch1_text`..`ch3_text` in both modes in
  place of `channel_text_light`; `platforms.tk` controls, strokes and focus; components
  `top_bar`, `wordmark`, `rail_settings`, `data_row`, `avatar`, `split_bar`, `report`; the
  scope's real heights; neutral tabs, switch, slider, menu check, spinner), then `SKILL.md`,
  `tokens.md`, `components.md`, `platform-mapping.md` and the four proofs. In the window the
  tab underline, the recording line, the drop ring (now the same ring for rows, headings and
  baseline headers) and the wordmark's glyph are `text1`, and Compare's legend is a plain key.
  `tests/test_design_model.py` reads the model and checks `theme.py`'s colours in both modes,
  its spacing and the top bar. `summary.number_runs` leaves an F-key followed by a number in
  the sans. The README banner (`tools/brand.py`, regenerated) draws the wordmark's glyph in
  `text1` and the short channel labels. The audit records each decision; `AGENTS.md` sections
  2 and 6; `CONTRIBUTING.md`.
- Checked: `validate.mjs` exits 0; `pytest` 176 pass, 1 skip with `xvfb-run`; `ruff check .`;
  the new test fails when a colour or spacing step in `theme.py` is changed by hand;
  `tools/window_shots.py shots --allow-fallback`, all 70 looked at (tabs, wordmark, recording
  line, drop rings, Compare's key in both modes); the proofs screenshotted in both modes. On
  Windows: see the PR.
- Open: the Windows list, on the dev PC.

## Windows checks on the dev PC (PR #33)

- Why: Melvin's step 4 on PR #33: the "Not checked on Windows" list on the final branch, with
  real Plex, at 100%, 125% and 150%, and the README images retaken.
- Changed: the README images, retaken in Plex (`2a72598`). Two focus failures found on Windows
  and fixed (`0d25fdd`): Tk on Windows draws no highlight ring on a label, so a focused tab
  showed nothing (each tab's label now sits in a frame that takes focus and carries the ring);
  and in dark mode the primary button's accent ring was its own yellow fill (its ring is
  `text1`). `platforms.tk.focus`, `components.md` and `platform-mapping.md` say so; a test pins
  both. The audit's stage 5 records each result, with evidence in
  `docs/project/audits/shots/s5-*.png`; `AGENTS.md` sections 2, 4, 8 and 10.
- Checked: on Windows: yes. `pytest` on Python 3.15: 177 pass, 1 skip. `tools/window_shots.py`
  at 100%, 125% and 150%, dark and light (210 shots); live: the work area at 150%, the hotkey
  error (a second window), keyboard focus at all three scales, a live theme switch.
- Open: light mode by Melvin's eye (screenshots through computer use shift colours on the HDR
  OLED; the tool's own images are exact).
