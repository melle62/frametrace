# The daily improvement report

A routine on **Grok Bot, Frametrace Research**: `Frametrace improvement report`, set up by Ari
on 2026-11-29 at `CRON_TZ=Europe/Stockholm 5 8 * * *` (08:05 Stockholm). Since 2026-11-30 it
is step d of Ari's daily chain, after the Skills PRs, instead of a clock time
(`docs/project/ai-team.md`); the prompt below is unchanged. It reads
everything and writes one report: the test Melvin should run today, plus proposals for the
skills, the Bots' instructions, research and the app. It proposes only.

Then (since 2026-11-29): the Skills Bot opens it as a PR, the chain's last step
(`docs/reports/`, branch `feature/report-<YYYYMMDD>`), and Claude's task works it on the branch (`bots/claude.md`,
section 2). Melvin runs the tests, and comments on or merges the PR.

Why after the Skills PRs (as at 08:05 before the chain): the Skills Bot reads the study logs
and, since PR #26, the Outcome of merged reports (its "Skills Bot" lines marked "Ready"), not
the report itself, so running after it costs nothing and lets the report see that morning's
skill PRs. The prompt's "06:10 digest and 06:40 run" mean the chain's steps a and b.

## The prompt (as saved, v2)

```
Frametrace improvement report. Read-only run: never write online, never open PRs or issues, never
edit the rules in bots/ (yours, the Skills Bot's or Claude's). You propose; Claude works your
report PR.

READ FIRST
1. https://raw.githubusercontent.com/melle62/frametrace/main/bots/research.md (your rules; they
   all still apply, incl. FRESHNESS and the measured / seen / guide / unknown tags).
2. Today's and yesterday's study logs under /workspace/frametrace/research/ and this morning's
   06:10 digest and 06:40 run.
3. The public dataset melle62/frametrace-data (branch data): exports, by_game stats, and what
   tools/aggregate.py counts as usable one-change pairs.
4. The repo melle62/frametrace on main: skills/ (every SKILL.md), AGENTS.md, open PRs and the
   "Claude review" comments on them, open issues.
5. Yesterday's report in /workspace/frametrace/research/reports/ (if any).

WRITE ONE REPORT, at most one screen per section, in this order:

TODAY: the single most valuable test for Melvin, in one line.

1. TESTS TO RUN (max 5, ranked by how much the result would change a skill)
   Each: game · benchmark tag · ONE setting change A -> B (everything else the same) · why
   (what is unknown or rests on one person) · runs needed (default: 2 per side, bundle vs
   bundle, same tag, same resolution) · what result would change which skill line.
   Prefer: guide claims with no measurement; pairs aggregate.py counts but from 1 person;
   settings a skill recommends without data; conflicts between guides and measurements;
   Discord/background-app settings (benchmark each before it is recommended).
   Never propose: CS2 Dynamic Shadows "Sun Only"; CS2 Global Shadow Quality "Low" (Medium is
   the lowest). Remind: close the Grok Bot window while benchmarking.

2. SKILL IMPROVEMENTS (max 5) — gaps, outdated lines, missing goals, lines without a source,
   wording that would confuse a user. Say which file and line, and whether it is ready for
   the Skills Bot under your normal rules or needs a test first.

3. INSTRUCTION IMPROVEMENTS (max 3) — changes to the Research Bot, Skills Bot or Claude's PR
   task (bots/claude.md) that would have prevented a mistake, a wasted run or a late export you
   saw.
   Give the exact proposed text and which file or schedule it goes in.

4. RESEARCH REQUESTS (max 5) — what to look up next and where (patch notes, credible guides,
   new games worth a study), and why it matters.

5. APP IDEAS (max 3) — Frametrace program changes the data points to (e.g. a settings reader a
   game lacks, captures that can't be compared, test data leaking into the inbox). Keep the
   app elegantly simple: say what it saves Melvin.

6. FOLLOW-UP — yesterday's items: done / still open / dropped, one line each.

Tag every claim measured / seen / guide (link + date) / unknown. No item without a reason. If a
section has nothing worth doing, write "nothing today".

Save it as /workspace/frametrace/research/reports/<YYYY-MM-DD>-improve.md and show the whole
report as your reply.
```

v2 is the saved routine as of the second report (2026-11-29 17:04, which says so): READ FIRST
names the raw `bots/research.md` on `main`, the bots line names `bots/` in the repo, and section
3 names Claude's PR task. When the saved routine changes, a report PR updates this copy in the
same words.

The saved prompt's save path (`<YYYY-MM-DD>-improve.md`) would overwrite a morning report when
the chain runs the report again that evening (2026-11-30). Since PR #37, `bots/research.md`
(WORKSPACE), which the prompt reads first, says to save a second report as
`<YYYY-MM-DD>-improve-2.md` and never overwrite. Adding the same line to the saved routine is
Melvin's (or Ari's): after the save path, "If that file already exists, save as
<YYYY-MM-DD>-improve-2.md (then -3) and never overwrite an earlier report."

READ FIRST item 5 reads yesterday's report from the Bot's own workspace, which doesn't have
Claude's Outcome. On 2026-12-02 the report repeated a test direction (Model / Texture Detail
High → Low) that the 2026-12-01 Outcome had turned around, because PR #43 wasn't merged yet.
Since PR #48, `bots/research.md` (WORKSPACE) says to read the previous report on `main`, or on
its `feature/report-<YYYYMMDD>` branch while the PR is open, and carry its Outcome over; and to
keep the report short on a day the data is unchanged.

## First report: test run 2026-11-29 14:20

Checked by Claude against `main` `76be5f4` and `data` `929dcc4`: every line number and quote it
cited was right, and the baseline bundle `20261127-220240-cs2` matched the capture (game
resolution 1920×1440 on the 2560×1440 monitor).

- TODAY / tests 1-3: split the CS2 skill's "MSAA + AO + Particle together −12% GPU time" into
  three one-change pairs on Dust Benchmark (Particle 0→2, MSAA 2→4, AO 0→2). Test 4: Global
  Shadow Quality High → Medium (never Low). Test 5: FH6 Discord quit vs Hardware Acceleration
  off (won't count until the ForzaTech reader exists).
- Skill fix ready: the `5edc7d2` cites (lines 299, 435) → `929dcc4`.
- Instruction proposals: AGENTS.md weekly → daily (done in the docs-in-repo PR); FRESHNESS
  addition; a review check that prose cites match the generated table (in `bots/claude.md`,
  check i). PR #22 had no Claude review by design: the old task only covered
  `feature/skill-*` branches.

## Second report: test run 2026-11-29 17:04 (PR #26)

Checked by Claude against `main` `08608c1` and `data` `929dcc4`: same TODAY and tests 1-5, no
new counted pairs. It caught that Melvin's PR #25 comment (FRESHNESS addition, raw READ FIRST
link) was merged unapplied, that `bots/skills.md` still called the aggregate weekly, and that
this file still recorded the v1 prompt. All three are fixed in PR #26.
