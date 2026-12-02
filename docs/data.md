# Data collection

Frametrace collects every capture, comparison and quick system test its users agree to share,
keeps all of it in
a public dataset, and lets only the reliable part into the game skills. Collecting is cheap and
a run nobody kept can't be collected later; judging quality happens afterwards, with all the
data in view. What's sent and how to delete it, in plain words: [PRIVACY.md](../PRIVACY.md).

```
Frametrace window ── share ──▶ inbox (Supabase, Stockholm)
  asks once, then every          submissions, deletions, private CSV bucket
  capture, comparison                   │
  and system test                       │
                                        │ daily export (GitHub Actions, OIDC), started
                                        │ by the inbox at 02:23 UTC (pg_cron)
                                        ▼
                         melle62/frametrace-data
                           data branch: one JSON per submission (no history)
                           releases csv-YYYY-MM: the CSVs
                                        │
                                        │ "done" → inbox: wakes Ari (Grok Bot), whose daily
                                        │ chain runs the Research and Skills Bots
                                        │
                                        │ daily: tools/aggregate.py (frametrace/quality.py)
                                        ▼
                         skills/frametrace-<game>/SKILL.md
                           "Community data" table, as a PR to main
                         docs/tweak-data.md
                           quick tests and one-tweak game pairs, same PR
```

## 1. In the window (`frametrace/share.py`)

- **Consent.** The banner asks once (`settings.json` `share`: null → true/false, plus
  `share_version`). Raising `share.CONSENT_VERSION` asks people who said yes again; people who
  said no aren't asked again. The rail has the toggle, the foot shows the state ("12 shared",
  "retries later") and **Delete my shared data**.
- **Contributor ID.** `Sharer.contributor` is `public_key(install ID)`: the first 16 hex
  characters of SHA-256(`frametrace-contributor:` + install ID), the same key the inbox files
  the data under. The install ID is made on the PC when the window first shows the foot (it
  used to wait for the first share), so the foot shows the ID with sharing on or off and asks
  nothing of the server. A click copies it and opens `contributors/<ID>.md` in the dataset when
  something was sent under it (`Sharer.total`), else the contributors list. The install ID is
  never shown: it authorizes `forget`.
- **What's sent.** `capture_bundle(result)` is `result.json` with these changes: the start time
  in UTC; `capture.other_presenters` becomes a count; `capture.foreground` becomes
  `foreground_is_game`; `game.window_title` and the CLI's `capture.source` go; `system.errors`
  becomes a count; then every string is scrubbed (user folders → `<user>`, e-mail addresses,
  Steam IDs and `userdata\<id>` → `<account>`). Labels, groups, benchmark tags (`user.benchmark`, the scene the user named), `user.bundle` (the bundle the user dragged a run
  into in the captures list), `user.baseline` (the baseline the user measured the run against:
  the folder name of one of the baseline's runs, a capture ID) and `user.advice` ("Changes suggested by" in Compare) are kept. A run an extension recorded also carries
  `capture.extension`, `capture.window_s`, `capture.measured_s`, `sections` and, when the game printed its own report, `game_report` (`docs/extensions.md`), kept as they are (strings scrubbed like the rest). `filtered_csv()` keeps the header and the rows of the
  game's process ID, gzipped, at most 50 MB. `system.tweaks` (each system tweak's state:
  on, off, custom, unknown, pending or n/a, since 2026-12-01; plus `game_fso` and `game_gpu`,
  the captured game's own per-game tweaks, without its path) goes with the rest of `system`.
- **Comparisons.** Opening a pair in Compare (or copying its prompt) notes it.
  `comparison_bundle()` holds both capture IDs, the game, the goal and target, the goal's status
  and verdict, the notes, every delta (A, B, change, status), the settings changed, whether
  they changed nothing yet results moved, the advice, whether it was copied, and each side's
  benchmark tag. A side that is a bundle is shared as the Compare view showed it, its runs
  combined: `a` / `b` is its newest run that counts, `a_runs` / `b_runs` every run that counts
  (oldest first; `null` for a single run), and the comparison's ID uses `bundle.<bundle id>`
  for that side. A pair of two scenes (another game, or another benchmark tag:
  `summary.same_scene()`) is never sent: Compare warns about it, and the aggregate couldn't use
  it anyway. It is checked when sending, so retagging the runs to one benchmark sends it.
- **System tests** (since 2026-12-01, consent version 2). A finished quick test from the
  System tweaks page is saved in `Documents\Frametrace\system-tests\<time>-tweaks.json` with
  the PC's `system` (as a capture records it, with every tweak's state); `systest_bundle()`
  keeps its version, start (UTC), runs and seconds, the steps with each run's metrics, the
  skipped tweaks, each tweak's result (verdict and each metric's median baseline and tweak
  value) and the drift, and `system` with its errors as a count, scrubbed like a capture. Not
  its text (made from the rest), no game, no CSV. Kind `systest`, its file name as the ID.
- **Sending.** `Sharer.sync()` runs on a worker thread after start, after each capture, after
  label, group, bundle and advice edits, after a comparison is noted, and after a quick test
  finishes. For each capture, comparison and system test it compares the SHA-256 of the bundle with what it sent last (`shared.json`) and
  sends only what changed; a CSV is sent once. When the inbox answers `csv_deferred` (too many
  CSVs waiting for the export), the bundles keep going but CSVs wait 6 hours. A network or
  server error stops the round, and the rest goes next time (there is no separate queue). A
  refused bundle (HTTP 400/413) is skipped. HTTP 410 means the install's data was deleted: the
  state resets and a new random ID is used. **Delete my shared data** calls `forget`, resets
  the state and turns sharing off.
- **Transport.** urllib; when Python can't verify the certificate (debloated Windows), Windows'
  `curl.exe`, as the PresentMon download does. `FRAMETRACE_SHARE_URL` overrides the endpoint
  (empty turns sharing off, and the window then never asks).

## 2. The inbox (`server/supabase`)

Supabase project `frametrace` (eu-north-1). Tables `submissions`, `deletions` and `config`
have row level security on and no policies, so only the edge functions (service role) can
touch them. The `csv` bucket is private, 50 MB per file, `application/gzip` only.

| Function | Who calls it | What it does |
|---|---|---|
| `POST /functions/v1/share` | the app | `{install, kind, id, schema, app, data, csv?}` (kind `capture`, `comparison` or `systest`; a CSV only for a capture): validates (UUID v4, id pattern, schema 1, JSON ≤ 512 KB, CSV ≤ 50 MB), refuses deleted installs (410), allows 2,000 submissions per contributor per day (429), moves rows from the install's old key (`renames`), upserts by (contributor, kind, id), and for a new CSV returns a signed upload URL (2 h) that the app PUTs the gzip to, unless 40 of the contributor's or 250 CSVs in all from the last day are still waiting for the export (`csv_deferred`) |
| `POST /functions/v1/forget` | the app | `{install}`: deletes the install's rows and CSVs under both its keys (new and old form), puts both on the deletions list |
| `POST /functions/v1/export` | the export workflow | `pull` (rows not exported yet, paged with an `after` cursor, signed CSV download URLs, the deletions and the renames) and `ack` (marks rows exported if they didn't change since; archived CSVs are removed from the bucket). `done` (the run has published the data branch: records it in `releases`, wakes Ari once a day, starts `aggregate.yml`; "The daily release" below). Accepts only a GitHub Actions OIDC token for `melle62/frametrace-data` on `refs/heads/main` |

**Contributor key** (since 2026-12-01): SHA-256 of `frametrace-contributor:` and the install
ID in lower case (`common.ts` `contributor()`, `KEY_PREFIX`), the same formula as the app's
`share.public_key()`; a test keeps the two equal. The install ID itself isn't stored. The
public dataset uses the key's first 16 hex characters: the contributor ID the window shows.
The install ID is 122 random bits, so the key needs no secret to stay one-way. Before, the key
was HMAC-SHA256 with a salt kept in the database (`config.contributor_salt`), which only the
server could compute. `share` moves an install's rows from that old key to the new one on its
first request after the change (`frametrace_move_contributor`, migration
`20261201000001_frametrace_contributor_key.sql`) and records the move in `renames`; the export
then moves the files in the dataset. Deleted installs are checked under both keys.

Free plan limits worth knowing: 500 MB database and 1 GB file storage. CSVs leave the bucket
at the daily export, and the caps above keep a day's worth (about 3 MB each) under the limit,
even when someone with hundreds of saved captures turns sharing on. Supabase pauses free
projects with too little database activity over 7 days (a few queries a day is enough, and it
e-mails a warning first); the daily export's queries keep it active.

## 3. The dataset (`melle62/frametrace-data`)

Its `tools/export.py` runs daily (and when the export's own code changes): pulls new rows,
moves the files of renamed contributors (the `renames` in its pull) to their new folder,
writes `captures/<game>/<contributor>/<id>.json`, `comparisons/…/<a>~<b>.json` and
`systests/<cpu>/<contributor>/<id>.json` (a system test has no game: it goes by CPU), uploads
each CSV as an asset of the month's `csv-YYYY-MM` release (900 assets per release, then
`csv-YYYY-MM-2`), removes deleted contributors' files and assets, writes `stats.json` and
the contributor pages (`contributors/<key>.md`: every capture and comparison under that ID,
linked, user text in code spans; `contributors/README.md`: every ID with its counts),
commits the tree as a single new root commit and force-pushes `data`, then acknowledges. The
branch therefore has no history. The run fails (and GitHub sends a notice) if most
acknowledgements are refused. Then it reports the release to the inbox (`done`, below). See
that repository's README for the record format.

### The daily release (since 2026-11-30)

GitHub started the scheduled exports 8-11 hours late every day, so the Bots' morning work read
the previous afternoon's data. The inbox now starts the run itself
(`server/supabase/migrations/20261130000001_frametrace_release.sql`):

- **02:23 UTC** pg_cron calls `frametrace_daily_release()`, which dispatches `export.yml`
  through GitHub's API with a fine-grained token kept in Supabase Vault
  (`github_actions_token`: Actions read and write on frametrace-data and frametrace, nothing
  else). **03:23 UTC** the same again, a no-op once the day's release has finished. GitHub's
  own schedule (04:17 UTC) stays as a fallback.
- **When the run has published**, `export.py` sends `done` with the workflow's `notify` mode.
  `frametrace_release_done()` records the run in `releases`, and for `daily` (once per UTC
  day), `always` (every time) or `test` it POSTs to Ari's "Frametrace data ready" routine on
  Grok Bot (`ari_webhook_url` and `ari_webhook_key` in Vault): a message with the run URL, new
  rows and counts per game and benchmark, plus `test` and `force` flags. Ari runs the Bots'
  daily chain (`docs/project/ai-team.md`). After the day's first `daily` release it also
  dispatches `aggregate.yml`.
- **Modes:** `daily` (the scheduled run and "Run workflow" by default), `always` (Melvin forces
  a release and a fresh chain), `test` (Ari only confirms the wake), `none` (pushes to the
  export's code).
- **Force a release** from SQL, since Claude sessions can't dispatch through GitHub's API:
  `select public.frametrace_dispatch('melle62/frametrace-data', 'export.yml',
  '{"notify": "always"}');`. What happened: `select * from public.releases order by id desc`,
  and the HTTP replies (kept about 6 hours) in `net._http_response` by `ari_request` and
  `aggregate_request`.
- A missing secret makes that step a no-op. Ari has its own 07:30 Stockholm fallback: if the
  chain hasn't started, it starts it and tells the Research Bot "EXPORT LATE".

## 4. Quality (`frametrace/quality.py`)

All of these are computed from the captures themselves, never from what a client claims.

**Capture score** (0–100, weighted share of passed checks):

| Check | Weight | Passes when |
|---|---|---|
| settings read | 3 | the game's settings were read from its config |
| game identified | 2 | a store ID, or the name from Steam or the exe's version info |
| long enough | 2 | at least 30 s |
| clean run | 2 | at most 1% of the time in hitches |
| complete capture | 1 | PresentMon wasn't killed, at least 1,000 frames |
| labelled | 1 | the user gave a label, a group or a benchmark tag |
| system read | 1 | CPU and GPU known |

**A pair** (A, B) is *comparable* when it's the same game (and build, when both have one), the
same system (CPU, main GPU and driver, RAM speed), the same display mode (primary display
resolution and refresh, present mode), lengths within 10%, settings read in both, the same
benchmark tag (`user.benchmark`, case and spaces ignored; both untagged counts as the same), and
the same scene: the per-second FPS curves correlate at r ≥ 0.8 over at least 10 s. A comparable
pair is **usable for costs** when exactly one setting changed, no system tweak did and both runs
are clean; **usable for tweaks** when exactly one system tweak changed (`system.tweaks`) and no
setting did; a **baseline** when nothing changed (no setting, no tweak); an **agreeing baseline** when the average and 1% low also
stayed inside run-to-run noise.

**A contributor** is *trusted* when they have at least one agreeing baseline pair or three
usable one-change pairs, and their captures average at least 60. Otherwise *contributing*
(or *new* without captures).

## 5. Into the skills (`tools/aggregate.py`)

Pairs come from four places, all per contributor:

- **Comparisons people opened**, with a bundled side combined from its `a_runs` / `b_runs`.
- **Consecutive setups of the same game and benchmark.** A setup is a row of the captures list:
  a single run, or a bundle (`user.bundle`) with its runs combined as the window combines them
  (`feed.combine`, a run that disagrees with the rest beyond noise left out). A bundle whose
  runs differ in settings, system, display, length or benchmark counts as its single runs.
  Runs of another benchmark are another scene, so Mirage runs never pair with Dust runs.
- **The runs inside each bundle**, one after another: repeats of one setup, so baselines.
- **Each row against the baseline the user bound it to** (`user.baseline`, same game and
  benchmark): the change the user measured against the reference of their session, even when
  other rows came between them.

Only usable pairs from trusted contributors count, grouped by
(setting, A value, B value). Per group, each contributor's runs are reduced to their median
first, then the median across contributors goes in the table, so one prolific contributor
can't outvote the rest. The table (between the `frametrace:community-data` markers in each
game skill and the template) shows runs, people, the change in average FPS, 1% low, CPU-side
1% low, GPU busy and PC latency, and the GPUs and resolutions behind it. A resolution is the
game's own when its settings say (`gamesettings.resolution()`: Source 2 `defaultres`, Unreal
`ResolutionSizeX`, Unity `Screenmanager Resolution Width`, and their heights), on the display
when that differs (`1920×1440 on 2560×1440`, CS2 stretched to 4:3); else the display's. The
shared rules tell the AI how to weigh it (similar hardware and more people first).

**Tweak data** (`docs/tweak-data.md`, between the `frametrace:tweak-data` markers, for the tweak
presets): one table of the shared quick tests, per tweak and the state it was switched to, with
how many tests said better, worse, mixed or same and each metric's median change (each
person's tests once), leaving out a test whose last baseline drifted from its first; and one of
game benchmark pairs in which only one tweak changed (`usable_for_tweaks`) from trusted
contributors, with the same columns as the skills' tables plus the games. Quick tests aren't
weighed by contributor level: a test judges itself (every run of one side beats every run of
the other) and drift leaves it out.

```
python tools/aggregate.py --data <checkout of the data branch>            # write the tables
python tools/aggregate.py --data <checkout> --check                       # exit 1 if stale
python tools/aggregate.py --data <checkout> --report                      # levels, pairs per benchmark, counted pairs
```

`.github/workflows/aggregate.yml` runs it after the day's first release (the inbox dispatches it; its own 04:53 UTC schedule is a fallback) and opens a PR when a table changed (a skill's or the tweak data).
It needs **Settings → Actions → General → Allow GitHub Actions to create and approve pull
requests** turned on in this repository.

## Changing what's collected

Add the field to `capture_bundle()`, `comparison_bundle()` or `systest_bundle()` (and its
test), describe it in
PRIVACY.md, and raise `share.CONSENT_VERSION` if people would want to know before it's sent.
Bump `share.SCHEMA` (and the server's `SCHEMA`) only for a change old readers can't handle.
