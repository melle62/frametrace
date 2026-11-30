# Start the export from Supabase and wake Ari when the data is ready

- Why: Melvin (2026-11-30) asked to force the data release so the Bots work on current data.
  GitHub started both scheduled exports 8-11 hours late every day (2026-11-30: 11:55 and 15:29
  UTC), so the 06:10 digest read the previous afternoon's data. He chose to have Supabase start
  the export on time and to message Ari when the data is ready, so the Bots' daily routines run
  as one chain. Replaces the 2026-11-30 report's proposal of a 19:23 UTC cron.
- Changed: migration `20261130000001_frametrace_release.sql` (pg_cron 02:23 + 03:23 UTC,
  `frametrace_dispatch`, `frametrace_daily_release`, `frametrace_release_done`, table
  `releases`, secrets in Vault); export function `done` action (v3); `aggregate.yml` schedule
  is a fallback; docs: `docs/data.md` "The daily release", AGENTS.md sections 2 and 10,
  `docs/project/ai-team.md` (the chain), `bots/README.md`, `bots/research.md` FRESHNESS,
  `docs/project/improvement-report.md`, `handover.md`, `trial-runs.md`, `server/supabase/README.md`.
  Paired with melle62/frametrace-data PR #2 (export.py reports `done`; workflow `notify` input).
- Checked: migration and function v3 deployed live; `deno check` passes; the SQL functions run
  without secrets (no-ops, test rows removed); only postgres (and the service role for `done`)
  can run them. Earlier the same evening a forced release (19:42 UTC, a push to
  frametrace-data's workflow file) published 2 waiting comparisons. On Windows: not needed
  (server only).
- Checked with the secrets in Vault (Melvin's token `frametrace-supabase` and Ari's webhook,
  2026-11-30 ~20:00 UTC): the token reads both repos' workflows (200); `frametrace_dispatch`
  started an export run (204, run 46500862700 within seconds); a `test` wake through
  `frametrace_release_done` reached Ari's routine (200, `success: true`; `releases` row 3).
- Open: merge frametrace-data PR #2 before 02:23 UTC, or the first scheduled run won't report
  `done` and Ari's 07:30 fallback starts the chain instead; Ari moving the Bots' five morning
  routines into the chain (Melvin's message); the token expires 2026-12 next year: renew it in
  Vault (`github_actions_token`).
