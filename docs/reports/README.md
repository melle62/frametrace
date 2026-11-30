# docs/reports/: daily improvement reports

The Research Bot writes one report a day (`<YYYY-MM-DD>-improve.md`): the one
test Melvin should run today, then tests, skill and instruction improvements, research
requests, app ideas and a follow-up on yesterday's report. It proposes only.

Since 2026-11-30 the report is step d of Ari's daily chain and can run twice in a day; a second
report that day is `<YYYY-MM-DD>-improve-2.md` (then `-3`), never an overwrite
(`bots/research.md`, WORKSPACE).

The Skills Bot opens each report as a PR (branch `feature/report-<YYYYMMDD>`, this one file).
Claude's PR task then works it on the same branch (`bots/claude.md`, section 2): does the
instruction, docs and small-fix items, hands skill items to the Skills Bot, leaves tests and
bigger features for Melvin, and adds an "Outcome" section to the report. Melvin comments (Claude
does what he asks) or merges. The prompt the Research Bot runs is in
`docs/project/improvement-report.md`.
