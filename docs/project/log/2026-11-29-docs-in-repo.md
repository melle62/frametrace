# Docs, bot rules and improvement reports live in the repo

- Why: Melvin (2026-11-29) wanted the daily improvement report to land as a PR that Claude
  works, with every PR from Claude or a Grok Bot keeping the docs current, so he only comments
  or merges. He chose: docs in the repo (the Project syncs them), skill items stay with the
  Skills Bot, the Bots' rules move into the repo.
- Changed: `docs/project/` (handover, AI team, improvement report, trial runs, FH6 config,
  moved from the claude.ai Project; finished-work records stay there as history),
  `docs/project/log/`, `docs/reports/`, `bots/claude.md` (Claude's one scheduled task, all PR
  kinds), `bots/README.md`, AGENTS.md (sections 2, 3, 9, 10), the PR template.
- Checked: `pytest`, `ruff check .`, `tools/sync_skills.py --check`. On Windows: not needed
  (docs only).
- Open: Ari sets up the Skills Bot's report-PR routine and the PR copying `research.md` and
  `skills.md` into `bots/`; Melvin points the review task at `bots/claude.md` and widens its
  filter; after the merge the old Project docs become pointers.
