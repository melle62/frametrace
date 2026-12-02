# Frametrace data server

The inbox behind "Share captures" in the Frametrace window (see `docs/data.md` and
`PRIVACY.md`). It runs on Supabase, project `frametrace` (eu-north-1, Stockholm).

- `migrations/`: the tables (`submissions`, `deletions`, `config`, `renames`) and the private
  `csv` bucket. `20261201000001_frametrace_contributor_key.sql`: the contributor key the app can
  compute too (the window shows it), and `frametrace_move_contributor`, which moves an install's
  rows from its old, salted key.
  Row level security is on with no policies: only the edge functions, which use the service
  role, can read or write.
- `functions/share`: the app uploads a capture, comparison or system test (`systest`, a quick
  test of tweaks) bundle; for a capture's CSV it gets a signed upload URL.
- `migrations/20261201000002_frametrace_systest.sql`: allows the `systest` kind. Apply it
  before deploying the `share` function that accepts it. Until both are live, the app's system
  tests get 400 "unknown kind" (or 500 if only the function is new); the app skips them and
  sends them again at its next sync, after captures and comparisons, so nothing else waits.
- `functions/forget`: deletes everything one install shared and lists it for removal from
  the public dataset.
- `functions/export`: the daily export workflow of
  [melle62/frametrace-data](https://github.com/melle62/frametrace-data) pulls new rows,
  acknowledges them and reports the finished release (`done`). It authenticates with a GitHub
  Actions OIDC token (no shared secret).
- `migrations/20261130000001_frametrace_release.sql`: the daily release. pg_cron starts the
  export at 02:23 UTC (retry 03:23) through GitHub's API; `done` records the run in `releases`,
  wakes Ari's "Frametrace data ready" routine on Grok Bot once a day and starts frametrace's
  aggregate workflow. Its three secrets live only in Vault: `github_actions_token`
  (fine-grained, Actions read and write on frametrace-data and frametrace), `ari_webhook_url`,
  `ari_webhook_key`. Details and how to force a release: `docs/data.md`, "The daily release".

Deploy with the Supabase CLI (`supabase functions deploy <name> --no-verify-jwt`) or the
dashboard. All three run with JWT verification off: `share` and `forget` are public by
design (validated, size-capped, rate-limited per install), `export` checks its own token.
