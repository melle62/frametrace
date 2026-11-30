# Design audit, stages 1 and 2: the design system, then the code against it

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
