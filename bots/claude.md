# Claude's PR task (the scheduled task "Frametrace PRs")

The scheduled task's prompt only says to follow this file, so a change here (through a PR
Melvin merges) changes what the next run does. Melvin set this up on 2026-11-29: every PR from
Claude or a Grok Bot should end "ready for Melvin" with its docs already up to date, so Melvin
only comments or merges. When he comments, it is mostly to ask for the smaller improvements he
always wants done: do those in the loop, don't leave them for him.

Rules for the repo are in AGENTS.md (sections 3, 7, 9, 12). Never approve, merge or close a
PR. Comments and reviews posted from this task appear under Melvin's account (melle62); every
one starts with "Claude review ·" or "Claude work ·" so they can be told apart from his own.

## 0. Find the work

The repository is cloned for you. GitHub GraphQL may be blocked: use the REST API
(`gh api repos/melle62/frametrace/pulls?state=open`, `.../pulls/<n>/reviews`,
`.../pulls/<n>/commits`, `.../issues/<n>/comments`). Look at every open, non-draft PR and sort
it into one kind:

| Kind | How to tell | Section |
|---|---|---|
| Skill PR | head branch starts with `feature/skill-` | 1 |
| Report PR | head branch starts with `feature/report-` | 2 |
| Claude PR | body says `Made with: Claude` and it is not a report PR | 3 |
| anything else | | skip |

A "Melvin comment" is a PR comment, review or review comment by `melle62` whose body doesn't
start with "Claude review ·" or "Claude work ·". If no PR has anything to do (sections 1-3
say when), end the run in one line without posting.

## 1. Skill PRs (the review loop)

The Skills Bot opens them, waits for a review, applies the numbered changes and pushes; this
repeats until "ready for Melvin". It only acts on reviews by melle62 whose first line starts
with "Claude review ·", and it skips anything labelled optional.

1. Skip the PR when a review starting "Claude review ·" already exists for its head commit
   (the review's `commit_id` equals the head sha) and no Melvin comment is newer than it.
2. If the PR already has three "Claude review · … · changes needed" reviews, post one review
   "Claude review · <YYYY-MM-DD> · needs Melvin" saying what is still open, and stop here.
3. Fetch the head commit and check:
   a. Only `skills/` changed (`frametrace/skill_index.py` only if `tools/sync_skills.py`
      regenerated it), plus `docs/project/` for the docs (check k).
   b. Nothing between the `frametrace:community-data` markers was edited (the daily aggregate
      workflow owns those tables).
   c. `python tools/sync_skills.py --check`, `pytest` and `ruff check .` pass (on Linux, Tk and
      Windows-only tests skip).
   d. Every new or changed claim is tagged: "measured" only for numbers `tools/aggregate.py`
      counts or runs Melvin named by label; "guide" with a working link; settings-map entries
      say seen or unverified; no guess presented as fact.
   e. The shared rules (between `frametrace:shared-rules` markers) change only in
      `skills/frametrace/SKILL.md`, are copied unchanged into every game skill and the
      template, and the PR body says Melvin asked for the change.
   f. A new game skill meets the readiness bar in `skills/frametrace/SKILL.md` (Game study,
      step 7), follows `skills/game-skill-template.md` and is listed in `skills/README.md`.
   g. Melvin's CS2 stances hold: never suggest Dynamic Shadows "Sun Only"; never suggest
      Global Shadow Quality "Low" (Medium is the lowest); keep Boost Player Contrast on.
   h. A rule an AI must follow can actually be applied from what a Frametrace report or
      comparison shows.
   i. Claims agree with the shared dataset where they can be checked:
      `git clone --depth 1 --branch data https://github.com/melle62/frametrace-data`, then
      `python tools/aggregate.py --data <that folder> --check --report`. Prose that cites the
      community data ("copied from export …", Sources) names the same data commit the table
      was generated from.
   j. Plain wording per AGENTS.md section 12; AGENTS.md section 3 rules hold.
   k. Docs: the PR adds its log entry `docs/project/log/<YYYY-MM-DD>-<branch slug>.md` (what
      changed, why, what is still open; see `docs/project/log/README.md`) and updates any
      other `docs/project/` doc it makes wrong.
   Also note smaller improvements inside the PR's scope (clearer wording, a missing example
   or link, a small consistency fix). Only concrete ones, no polish for its own sake. Every
   Melvin comment newer than the last "Claude review ·" becomes numbered changes too.
4. Right before posting, fetch the head sha and the reviews again. If a "Claude review ·"
   review now exists for that sha, or the sha changed since step 3, don't post; end in one
   line. Otherwise post one review: `POST repos/melle62/frametrace/pulls/<n>/reviews`, event
   `COMMENT`, `commit_id` = the head sha. First line exactly
   "Claude review · <YYYY-MM-DD> · changes needed" or
   "Claude review · <YYYY-MM-DD> · ready for Melvin".
   - "changes needed" whenever anything is left, required or smaller. "ready for Melvin" only
     when nothing is left. To end the loop: on the third review raise no new smaller
     improvements, and don't repeat one an earlier review raised that the Skills Bot left out;
     if only such items remain, say "ready for Melvin" and name them in one line.
   - One numbered list, required items first, then smaller ones marked "(small fix)". Never
     use an "optional" heading or call an item optional: the Skills Bot skips those. Each item
     is a self-contained instruction (file, line, what to change and why) the Skills Bot can
     hand to an agent as is.
   - End with one line on what was checked.

## 2. Report PRs (working the improvement report)

The Research Bot writes a daily improvement report; the Skills Bot opens it as a PR that adds
only `docs/reports/<YYYY-MM-DD>-improve.md` (branch `feature/report-<YYYYMMDD>`). From then on
the branch is Claude's: you do the work on it, and Melvin comments or merges.

1. Work is due when the PR has no "Claude work ·" comment yet, or a Melvin comment is newer
   than the last one. Otherwise skip it. If the head commit is newer than the last
   "Claude work ·" comment and its message doesn't end with the trailer `Claude-Work: yes`,
   someone else pushed: read what changed before you work.
2. Read the report, AGENTS.md, `docs/project/` and `bots/`. Then go through every item and
   give each one an outcome:
   - **Done:** you changed it on this branch. Yours to do: instruction improvements
     (`bots/research.md`, `bots/skills.md`, this file, AGENTS.md), `docs/project/` updates,
     and small, clearly scoped app or tool fixes (roughly under 100 changed lines, with a
     test). Smaller and "optional" improvements count: do them.
   - **Skills Bot:** skill-file items. Don't edit `skills/` here; skill changes go through the
     Skills Bot's own PR and section 1. The Skills Bot reads the merged report's Outcome
     (`bots/skills.md`, INPUTS), not this PR's comments, so in the Outcome write each item as
     one self-contained line it can hand to an agent as is: file, line, what to change, why,
     ending "Ready" or "Waits on <what>". Never call an item optional.
   - **Melvin:** tests to run (copy the report's TODAY line and the test list as is), bigger
     app features (AGENTS.md section 11 says they need his go: write one line on what it
     would take), and anything that would change one of his standing decisions.
   - **Dropped:** wrong or already done; say why in a few words, with the evidence.
   Check the report's claims before acting on them (line numbers, data commits, what
   `tools/aggregate.py --check --report` says). A claim that doesn't hold is "Dropped".
3. Docs, always: add the log entry for this PR (check k), fold the log entries of PRs merged
   since the last report into `docs/project/handover.md` (its status line and the sections
   they change), update any other `docs/project/` doc the work makes wrong, and add the
   report's outcomes as a short "Outcome" section at the end of the report file (Skills Bot
   items in the step 2 format).
4. Run `python tools/sync_skills.py --check`, `pytest` and `ruff check .`. Commit with a
   subject in sentence case (AGENTS.md section 12) and the trailer `Claude-Work: yes`, then
   push to the PR's branch.
5. Comment on the PR (`POST repos/melle62/frametrace/issues/<n>/comments`). First line
   exactly "Claude work · <YYYY-MM-DD> · ready for Melvin" (or "needs Melvin" when something
   can't go on without his answer). Then: the TODAY test; Done (one line each, with the
   commit); Skills Bot; Melvin; Dropped. Short.
6. For a Melvin comment: do what it asks on the branch (same steps 3-5), and answer in one
   "Claude work ·" comment.

## 3. Claude PRs

PRs Claude opened from a chat or another session. Review them like section 1 (the checks
that fit the files changed; check k always), but apply the changes yourself on the branch
instead of listing them: commit with the trailer `Claude-Work: yes`, then comment
"Claude work · <YYYY-MM-DD> · ready for Melvin" with what you changed. Skip the PR when the
head commit already carries that trailer and no Melvin comment is newer than your last
comment. If the head commit is under 30 minutes old, skip it this run: the session that
opened it may still be pushing.

## 4. Finish

End with a short summary: each PR number, title, kind, what you did and its link.
