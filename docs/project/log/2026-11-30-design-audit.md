# Design audit, stage 1: the design system

- Why: Melvin asked for a five-stage design audit against hue (github.com/dominikmartn/hue)
  and the Frametrace design rules; stage 1 audits `design/frametrace-design/` itself.
- Changed: added `docs/project/audits/design-audit.md` with the stage 1 findings (50 rows:
  5 P1, 37 P2, 8 P3). No design or app file changed.
- Checked: `node <hue>/scripts/validate.mjs design/frametrace-design` passes (0 ERROR,
  0 WARN); every file:line reference in the table resolves. On Windows: no (nothing to run).
- Open: stages 2 to 5; fixes wait until the audit is done. S1-03 and S1-35 change rules in
  `AGENTS.md` section 6, so they need Melvin's call. S1-01 also affects the app (light-mode
  primary button hover).
