# bots/: the AI team's instructions

Each AI on the team reads its standing instructions from this folder on `main` at the start of
every run, so an instruction change is a PR like any other: proposed (usually in a daily
improvement report), made on a branch, merged by Melvin. Nothing else holds the rules: the
Grok Bots' workspace copies are only caches of these files.

| File | Who reads it | When |
|---|---|---|
| `research.md` | Grok Bot, Frametrace Research | every run (digest, game research, improvement report: steps of Ari's daily chain) |
| `skills.md` | Grok Bot, Frametrace Skills | every run (skill PRs and report PR in Ari's daily chain, applying reviews) |
| `claude.md` | Claude's scheduled task "Frametrace PRs" | every run (on PR events, and hourly 08:53-22:53 Stockholm) |

`research.md` and `skills.md` were copied in from the Bots' workspace by the Skills Bot (one
PR, the text unchanged). Until that PR merges, the workspace copies are still the rules.

Raw links for the Bots:

- https://raw.githubusercontent.com/melle62/frametrace/main/bots/research.md
- https://raw.githubusercontent.com/melle62/frametrace/main/bots/skills.md

Who does what, the schedules and how a PR moves: `docs/project/ai-team.md`.
