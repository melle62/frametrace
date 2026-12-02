# cs2 skill: one-change MSAA None, CMAA2, Shader and Texture Filtering costs (#42)

- Why: Research's 2026-12-01 03:40 CET digest, export `fec4eaf`, counted 16 Dust Benchmark
  one-change pairs, 7 of them new or updated. The table on main is stale and is left to
  PR #41. This adds the matching prose plus the Ready settings-map 16X row from the
  Outcome of `docs/reports/2026-11-30-improve-2.md`.
- Changed: `skills/frametrace-cs2/SKILL.md`, `docs/project/handover.md` Next steps item 1,
  plus this log. Nothing inside the `frametrace:community-data` markers.
- Checked: `python tools/sync_skills.py` and `--check` (in sync), `pytest` (171 passed,
  15 skipped), `ruff check .` (clean). `tools/aggregate.py --check` is expected to exit 1
  until PR #41 merges. Not checked on Windows: n/a.
- Open: Global Shadow Quality → Very High, Model / Texture Detail, one Trilinear run, and
  FSR are still unmeasured. Never suggest Global Shadow Quality Low or Dynamic Shadows
  "Sun Only". MSAA None and CMAA2 keep the grate warning. The community-data table awaits
  PR #41.
