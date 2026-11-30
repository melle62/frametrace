# Design audit, stages 1 to 3: the design system, the code against it, the components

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
