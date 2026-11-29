# docs/reports/: daily improvement reports

The Research Bot writes one report a day (`<YYYY-MM-DD>-improve.md`, 08:05 Stockholm): the one
test Melvin should run today, then tests, skill and instruction improvements, research
requests, app ideas and a follow-up on yesterday's report. It proposes only.

The Skills Bot opens each report as a PR (branch `feature/report-<YYYYMMDD>`, this one file).
Claude's PR task then works it on the same branch (`bots/claude.md`, section 2): does the
instruction, docs and small-fix items, hands skill items to the Skills Bot, leaves tests and
bigger features for Melvin, and adds an "Outcome" section to the report. Melvin comments (Claude
does what he asks) or merges. The prompt the Research Bot runs is in
`docs/project/improvement-report.md`.
