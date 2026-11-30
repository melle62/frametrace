# cs2 skill: one-change MSAA, Particle, AO and shadow costs (#36)

- Why: Research's 2026-11-30 21:15 CET digest, export `dc72777`, counted new Dust Benchmark
  one-change pairs. The community-data table on main already shows them. This adds the
  matching prose.
- Changed: `skills/frametrace-cs2/SKILL.md` and `docs/project/handover.md`, plus this log.
  Nothing inside the `frametrace:community-data` markers.
- Checked: `python tools/sync_skills.py` and `--check` (in sync), `pytest` (165 passed,
  13 skipped), `ruff check .` (clean). Not checked on Windows: n/a.
- Open: MSAA 2X → CMAA2, Global Shadow Quality Medium or High → Very High, Model / Texture
  Detail, Shader Detail, Anisotropic 4X → 16X and one Trilinear run, and FidelityFX Super
  Resolution are still unmeasured. Never suggest Global Shadow Quality Low or Dynamic
  Shadows "Sun Only".
