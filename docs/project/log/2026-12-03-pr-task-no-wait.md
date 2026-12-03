# Claude's PR task works a new Claude PR on its next run (#61)

- Why: Melvin didn't want to wait (2026-12-03). The task "Frametrace PRs" skipped a Claude PR
  whose head commit was under 30 minutes old, so a fresh PR could wait one extra hourly run.
- Changed: `bots/claude.md` section 3 drops the 30-minute wait. In its place: if the push is
  refused because the opening session pushed again, fetch, merge and push again (no
  force-push). AGENTS.md section 9, item 2 says the task may finish any open Claude PR.
- Checked: docs only; `pytest` and `ruff check .` pass. On Windows: not needed.
- Open: nothing. Ready for Melvin.
