# Read the game's video config, not the Workshop Tools' (#62)

- Why: Melvin's first settings queue (Auto CS2 Benchmark 0.4.0, 2026-12-03 16:02) stopped
  after run 1: its check found `msaa_samples` 4 in the run's `result.json` where his
  `cs2_video.txt` has 0. That run's `game_settings.source` was `cs2_video_tools.txt`: the CS2
  Workshop Tools (Hammer, used for the benchmark map) keep their own video config next to the
  game's, `*video*.txt` matches both, and the reader takes the newest. On the dev PC every CS2
  run from 2026-12-02 on recorded the Tools' MSAA 4X, Global Shadow Quality High and Model /
  Texture Detail High, while the game ran None, Medium and Low (runs up to 2026-12-01 read
  `cs2_video.txt`).
- Changed: `gamesettings._not_the_game_s()`: a Source 2 file with "tools" or "default" in its
  name isn't the user's. `source2_candidates` leaves such video configs out (new), and
  `source2_convar_files` uses the same rule (it already left out "default"). The frametrace-cs2
  skill's settings map says so, and which runs recorded the Tools' settings.
- Checked: `tests/test_goals_game.py`: a newer `cs2_video_tools.txt` and
  `cs2_machine_convars_tools.vcfg` next to the game's files are passed over, and with only the
  Tools' file nothing is read (fails on `main`). `pytest` with Tk (Linux, Xvfb), `ruff check .`,
  `tools/sync_skills.py --check`. On Windows: no; seen on the dev PC's files (read only).
- Open: the runs of 2026-12-02 and 2026-12-03 still carry the Tools' settings in their
  `result.json`, and any of them that were shared do in the dataset. Melvin decides whether to
  repair them (`cs2_video.txt` hasn't changed since 2026-12-01 00:23, so its values are what
  those runs ran with). Ready for Melvin.
