# The AI team (Grok Bots + Claude)

State on 2026-11-30. AGENTS.md (sections 9 and 10) has the rules every AI follows; `bots/` has
each AI's standing instructions; this doc says who does what, the schedules and how work
moves. Setup history with every paste-in message: the Project artifact
[Grok Bot setup: Frametrace Research Bot](https://claude.ai/artifact/BrrBme2vQq4CfcEAfBW8xF).

## Who does what

- **Melvin** merges. Nothing reaches `main` without his merge. He comments on a PR when he
  wants something changed; the PR's worker (Claude or the Skills Bot) does it in the loop.
- **Claude**: features, design, data analysis, Windows checks on the dev PC (through the
  Claude desktop app), and the scheduled task **"Frametrace PRs"** (`bots/claude.md`), which
  reviews Skills Bot PRs, works the daily report PRs and finishes Claude's own PRs.
- **Ari** (Melvin's chief-of-staff Grok Bot): sets up and checks the Frametrace Bots'
  routines for Melvin. It can't add a routine to another Bot itself; it asks that Bot to.
  Since 2026-11-30 it runs the **daily chain** (below) when the inbox wakes its routine
  "Frametrace data ready".
- **Grok Bot, Frametrace Research** (shared cloud computer): reads the dataset
  (`melle62/frametrace-data`, branch `data`), the repo and the web; never writes online. Keeps
  one study log per game under `/workspace/frametrace/research/`, every line tagged measured
  (community: only what `tools/aggregate.py` counts) / seen (dataset) / guide (link + date) /
  unknown. Writes the daily improvement report. Rules: `bots/research.md`.
- **Grok Bot, Frametrace Skills**: turns what research marks ready into PRs on `skills/` only,
  one open PR per game, through a **Cursor cloud agent** (no GitHub token on the shared
  computer), branch `feature/skill-<slug>-<date>`; opens the daily report PR. Applies only a
  review's numbered changes and pushes nothing after "ready for Melvin". Rules:
  `bots/skills.md`.

Both Grok Bots run in the **Grok Bot desktop app** on Melvin's PC. The built-in browser in the
Claude app is signed in to GitHub as melle62, not to grok.com.

## How a PR moves (Melvin's decision, 2026-11-29)

Every PR, whoever opens it, ends "ready for Melvin" with its docs already up to date:

- **Skill PR** (Skills Bot): Claude reviews each head commit ("Claude review · <date> ·
  changes needed | ready for Melvin | needs Melvin"), the Skills Bot applies the numbered
  changes, repeat; after three "changes needed" rounds it goes to Melvin. Smaller
  improvements are numbered changes too, never "optional".
- **Report PR** (Skills Bot opens it, Claude works it): Claude does the instruction, docs and
  small-fix items on the branch, hands skill items to the Skills Bot, lists tests and bigger
  features for Melvin, then comments "Claude work · <date> · ready for Melvin". The hand-off
  is the report's Outcome: one self-contained "Skills Bot" line per item, "Ready" or
  "Waits on <what>"; the Skills Bot reads it once the report is merged.
- **Claude PR**: the task reviews it like a skill PR and applies its own changes.
- **Docs:** every PR adds `docs/project/log/<date>-<slug>.md` and fixes any `docs/project/`
  doc it makes wrong; the report work folds merged entries into `docs/project/handover.md`
  daily. The claude.ai Project syncs the repo, so merged docs reach it on their own.
- **Melvin comments** on any of these: the next run turns the comment into work (Claude) or
  numbered changes (Skills Bot), the same day.

## Claude's task "Frametrace PRs"

Melvin's task at claude.ai/code/routines (`trig_01PmRo8zHgPrpcDRyzZobviG`, created as "Review
Frametrace skill PRs" on 2026-11-27). A Claude session can't edit a task Melvin created, so
its prompt only points at `bots/claude.md`; changes to that file reach the task through a PR.

- **Repository:** `melle62/frametrace`. **Cloud environment:** Default. **Connectors:** none.
- **Triggers:** GitHub event, Pull request, actions `opened`, `synchronize`, `reopened`;
  filters Head branch starts with `feature/`, Is draft equals `false`. Plus a schedule,
  hourly 08:53-22:53 Stockholm, which picks up Melvin's comments (comments don't send a pull
  request event).
- **Identity:** posts as melle62. The Skills Bot only acts on reviews from melle62 starting
  "Claude review ·".
- **If a run stops on a permission prompt:** open the run from the task's History and answer.
- **Prompt:**

```
Follow the instructions in bots/claude.md in the cloned melle62/frametrace repository
(main branch), from section 0. They say which open PRs need work and what to do. Read the
file fresh every run; it changes through merged PRs.
```

Prompt history: v1 posted two reviews per commit; v2 re-checked before posting; v3
(2026-11-28) put smaller fixes in the numbered list; v4 (2026-11-29) moved everything into
`bots/claude.md` and added report PRs, Claude PRs and the docs check.

## Schedules (daily; Melvin works on Frametrace daily)

Since 2026-11-30 the morning work is one chain that starts when the data is ready, not five
clock times (Melvin's ask: GitHub started the exports 8-11 hours late, so the Bots read the
previous afternoon's data). How the release works: `docs/data.md`, "The daily release".

Stockholm times are winter time (CET); the UTC jobs run an hour later in Stockholm in summer.

| Stockholm time | Who | What |
|---|---|---|
| 03:23 (retry 04:23) | Supabase → GitHub (frametrace-data) | pg_cron dispatches the export (02:23 UTC); about 2 min later the data branch is current |
| right after | Supabase | the export's `done`: wakes Ari's "Frametrace data ready" routine (once a day) and dispatches the aggregate PR (`aggregate.yml`) |
| right after the wake | Ari | the chain, each step once the one before has finished: |
| | a. Research | digest of the dataset, with the FRESHNESS check |
| | b. Research | one game forward + a proven-settings pass |
| | c. Skills | PRs for anything new that's ready |
| | d. Research | improvement report → `/workspace/frametrace/research/reports/` |
| | e. Skills | opens today's report as a PR (`feature/report-<YYYYMMDD>`) |
| 07:30 | Ari | fallback: if the chain hasn't started today, start it and tell Research "EXPORT LATE" |
| 05:17, 05:53 | GitHub | fallback schedules for the export and the aggregate (a late run is idle; Ari is woken at most once a day) |
| on PR events, and hourly 08:53-22:53 | Claude | "Frametrace PRs" (`bots/claude.md`) |
| on a Claude review (or hourly 08:15-23:15) | Skills | apply the review |

Ari's routine "Frametrace data ready" (webhook trigger; set up from Melvin's message of
2026-11-30): the body has `message`, `run` (the export run's URL), `new_rows`, `dataset`
(counts per game and benchmark), `test` (only confirm "Frametrace wake received") and `force`
(Melvin forced the release: run the chain again even if it ran today). The chain runs at most
once per Stockholm day otherwise; a failed step is noted and the chain goes on; Ari ends with
one line per step. Its URL and key live only in Supabase Vault (`ari_webhook_url`,
`ari_webhook_key`).

Grok Bot and Cursor cloud agents share one weekly usage pool on the X Subscription.

## Loop tests

- **2026-11-27 → PR #16** (CS2 guide costs and a one-setting run plan): first automatic loop,
  review 3 s after the PR opened, two rounds, merged in ~15 min. Fixed afterwards: two reviews
  per push, and the Skills Bot acting on optional notes after "ready for Melvin".
- **2026-11-28 → PR #21** (measured HDR and Global Shadow Quality pairs, Dust Benchmark):
  first 3 usable one-change pairs (all Melvin's), the Research Bot flagged `game.exe` test
  captures (fixed by PR #20), three review rounds after Melvin's comment, merged.
- **2026-11-29:** the first improvement report (test run 14:20) was correct on every line and
  data commit it cited; its proposals led to this flow.

## Findings

- **Discord's Hardware Acceleration** caused CS2's clean/hitchy split. Benchmark map, 89 s, same
  34 settings, two runs each: Discord quit 1% low 229 FPS (0.0% in hitches); defaults 155 FPS
  (2.9%, hitches 100-119 ms apart); Hardware Acceleration off 214 FPS (0.06%).
- **Grok Bot's desktop window** draws ~224 frames/s: close it while benchmarking.
- **FH6:** no FH6 pair counts until a settings reader exists (`docs/project/fh6-config.md`).
- **GitHub schedules run late:** the 02:23 UTC export ran at 11:02 UTC on 2026-11-27; on
  2026-11-29 neither scheduled export had started by the 06:10 digest (the run started
  10:41 UTC). Since PR #26, `bots/research.md` FRESHNESS says "EXPORT LATE" when neither of
  the day's exports has started by the digest. Both started 8-11 hours late every day through
  2026-11-30, so since then the inbox starts the export and the export wakes Ari's chain.

## Open

1. AGENTS.md section 10 said game research is weekly: fixed in the docs-in-repo PR.
2. From the first report: the CS2 skill's `5edc7d2` cites → `929dcc4` and the costs-not-advice
   line: done in PR #29. The FRESHNESS addition and READ FIRST raw link are in `bots/research.md`
   since PR #26.
3. FH6 settings reader (ForzaTech) and an app check for other apps drawing frames.
4. Turn on "Automatically delete head branches" (merged branches pile up).
