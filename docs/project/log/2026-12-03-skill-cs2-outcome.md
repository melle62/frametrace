# cs2 skill: Model / Texture Detail runs Low → High, seen 0 = Low, Shader '1 run' (#59)

- Why: the three "Skills Bot" lines in the Outcome of `docs/reports/2026-12-01-improve.md`
  waited on PR #42; it merged on 2026-12-02.
- Changed: `skills/frametrace-cs2/SKILL.md` (Not measured yet item 2, settings-map
  `videocfg_texture_detail` row, "1 run" beside Shader Detail's −3.8% avg / +7.0% GPU
  busy in By goal); nothing inside the community-data markers; no number added.
- Checked: `python tools/sync_skills.py` and `--check` (in sync), `pytest` (288 passed,
  39 skipped), `ruff check .` (clean). `tools/aggregate.py --check` against data
  `a69db08` exited 1 (the community-data table is out of date); expected until PR #58
  merges. Not checked on Windows: n/a.
- Open: Model / Texture Detail Low → High is still unmeasured (Melvin's test 1); Shader
  Low → High is still 1 run (test 2); the Particle Detail CPU-side 1% low rule still waits
  on Melvin's test 2; never suggest Global Shadow Quality Low or Dynamic Shadows "Sun
  Only"; the community-data table awaits #58.
