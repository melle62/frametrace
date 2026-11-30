# Docs after the design audit: README, handover, AGENTS.md (#34)

- Why: Melvin asked to update the README and the docs on GitHub, and the context, after PR #33
  (the design audit) merged.
- Changed: README: keyboard use (Tab, ← →, Space; Ctrl+click, Ctrl+G, Esc), the display scale
  and work area, the Design section's yellow rule, WCAG AA and the model test, the repo
  layout's `docs/`, a roadmap line for the audit. `docs/project/handover.md`: status (`main` =
  PR #33, no open PRs, test counts, dataset `5844d02`: 80 captures, 27 comparisons, 8 usable
  pairs), the audit in the docs table, the baseline, scope and design decisions, what's built,
  the eight measured CS2 pairs, notes for Claude on the dev PC, next steps, and PRs #28-#33
  folded in. `AGENTS.md` section 2 (`main` = PR #33; what `window_shots` at 125% and 150%
  covered for PRs #11, #13 and #28, and what still needs hands) and section 10.
  `docs/project/trial-runs.md`: the 2026-11-30 pairs.
- Checked: no code changed; `pytest` and `ruff check .` pass. On Windows: n/a.
- Open: the CS2 skill's Measured costs prose still cites export `929dcc4` and three pairs (a
  Skills Bot item); light mode by Melvin's eye.
