# Warn on a comparison of two scenes and don't share it (#38)

- Why: the 2026-11-30 evening report (app idea 1, PR #37). Someone shared `223627` (Mirage) ~
  `005544` (Dust) as a comparison, "B is worse". `aggregate.py` already ignores such pairs, but
  the app let it be made and shared. Melvin gave the go on 2026-11-30.
- Changed: `summary.scene_notes()` and `summary.same_scene()` (another game, or another
  benchmark tag; both untagged counts as one scene, as in `same_benchmark`); `compare_verdict`
  uses them. Compare shows those two notes with a warning lamp instead of info, and with
  sharing on they end "Not shared as a comparison." `Sharer._sync_pair` doesn't send a pair of
  two scenes (`Outcome.skipped`); it checks at send time, so retagging the runs to one
  benchmark sends the pair. Docs: PRIVACY.md (what a comparison is), `docs/data.md`
  (Comparisons), `components.md` (Compare notes), AGENTS.md section 2 (Benchmark tags).
- Checked: `pytest` 167 pass, 14 skip; with `xvfb-run` on Python 3.12 (Tk) 180 pass, 1 skip;
  `ruff check .` clean. New tests: a cross-scene pair is never sent and goes out once retagged;
  `scene_notes`; the window's warning lamp and line. On Windows: no.
- Open: the warning lamp and the line on the dev PC (Compare two runs of different benchmarks
  with sharing on).
