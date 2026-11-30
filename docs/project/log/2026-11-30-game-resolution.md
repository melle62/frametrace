# Name the game's own resolution in the community tables (#40)

- Why: the 2026-11-30 evening report's Outcome (PR #37): the tables named the display's
  resolution (2560×1440) while every CS2 pair was measured at the game's 1920×1440 (4:3
  stretched), so someone at native 1440p would read them as their own numbers. Melvin chose
  (2026-11-30) to name the game's resolution.
- Changed: `gamesettings.resolution()` reads the game's resolution from its read settings, per
  engine (Source 2 `defaultres`/`defaultresheight`, Unreal `ResolutionSizeX`/`Y`, Unity
  `Screenmanager Resolution Width`/`Height`). `tools/aggregate.py` `resolution()` labels a row
  `1920×1440 on 2560×1440` when the two differ, the game's alone when it matches or there's no
  display, else the display's. The CS2 table regenerated from `data` `dc72777` with the tool:
  only "Measured on" changed (`RTX 4070 Ti SUPER (1920×1440 on 2560×1440)`), every number is
  the same. Pairs are still judged on the display (`quality`'s "same display"); the game's
  resolution is a setting, so a pair that changes it isn't one change of anything else.
  Docs: `docs/data.md` (the table).
- Checked: `pytest` 167 pass, 13 skip; with `xvfb-run` on Python 3.12 (Tk) 179 pass, 1 skip;
  `ruff check .` clean; `aggregate.py --check` exit 0 on `dc72777`; `sync_skills.py --check`.
  New tests: the resolution per engine; the row label for each case. Merges cleanly with
  PR #36 (no overlap with the table). On Windows: not needed (no window or capture change).
- Open: nothing.
