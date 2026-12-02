# Share quick system tests with the dataset, and a tweak data table

- Why: Melvin asked (2026-12-01) how a quick test reaches the dataset: it didn't. The inbox
  only took captures and comparisons, and `tools/aggregate.py` ignored tweak pairs. His
  answer to the plan: "Do both" (the page remembering results went into #44; this is the
  second part), as a separate PR he approves before anything is deployed.
- Changed, app: `share.systest_bundle()` (the saved quick test: version, start in UTC, runs,
  seconds, steps with each run's metrics, skipped tweaks, results, drift, and `system` with
  its errors as a count; scrubbed; not its text), `Sharer.sync(captures, systests)` sends kind
  `systest` with the file name as its ID (`shared.json` keeps `systests`),
  `share.load_systests()`, `share-preview` takes a test's `.json` file. `CONSENT_VERSION` 1 →
  2, so people who said yes are asked again; the banner names system tests and tweak
  presets. The window saves each finished quick test with the PC's `system` (as a capture
  records it, with every tweak's state) and kicks sharing. `Queue.as_record()` results carry
  each tweak's `target` and `verdict`.
- Changed, server (not deployed): migration `20261201000002_frametrace_systest.sql` (the
  `submissions.kind` check allows `systest`) and the `share` function accepting the kind (no
  CSV). Apply the migration first; until both are live, system tests get 400 or 500 and are
  sent again at the next sync, after everything else. Numbered `000002` because #45's
  contributor-key migration is `20261201000001`: two files with one version would clash.
- Changed, dataset (melle62/frametrace-data, its own PR): `tools/export.py` writes
  `systests/<cpu>/<contributor>/<id>.json`, counts them in `stats.json` (`systests`,
  `systest_cpus`) and the commit message; deletions remove them; its README describes the
  record.
- Changed, aggregate: `docs/tweak-data.md` (new, generated between `frametrace:tweak-data`
  markers): quick tests per tweak and state (verdict counts, each metric's median change, each
  person once; a test whose baseline drifted is left out) and game pairs in which only one
  tweak changed, from trusted contributors. `aggregate.yml` commits it with the skills.
- Docs: PRIVACY.md ("A system test"), `docs/data.md`, README, AGENTS.md (state, rules 6 and 8,
  commands, code map), `server/supabase/README.md`, `docs/project/system-tweaks.md` (Data,
  Presets step 4, follow-ups).
- Checked: `pytest` 228 pass, 24 skip; with `xvfb-run` on Python 3.12 247 pass, 5 skip;
  after merging #44's safety review, 244 pass, 26 skip (Tk not installed); `ruff check .`
  clean; `tools/aggregate.py --check` against the dataset clean; the dataset repo's tests 12 pass. New tests: the bundle and its
  upload, sent once; the window's saved record and share kick; the dataset's systest path,
  stats and deletion; the tweak tables and the doc's markers. The TypeScript change wasn't
  type-checked here (no Deno). On Windows: no.
- Merged `main` again on 2026-12-02 (after #45 and #47): conflicts in PRIVACY.md (kept the
  system-test paragraph and #45's contributor ID text), `docs/data.md` (the `share` row keeps
  both `systest` and `renames`; the export writes `systests/` and moves renamed contributors)
  and `docs/project/system-tweaks.md` (follow-ups: the tweak table is this PR's
  `docs/tweak-data.md`, the fullscreen flag shipped in #47). `pytest` 255 pass, 30 skip;
  `ruff check .` clean; skills in sync.
