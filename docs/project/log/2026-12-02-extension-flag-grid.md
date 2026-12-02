# Extension flags as a grid of checkboxes under the options row

- Why: Melvin, 2026-12-02: Auto CS2 Benchmark's settings queue gets one checkbox per CS2
  setting (11), his choice. The panel drew every option in one row with Start packed last, so
  the checkboxes pushed Start off the panel; a long run line did the same to Stop.
- Changed: `gui.App._ext_options`: Start is packed first; `int`, `choice` and `text` fields stay
  in its row, and flags go under it as a grid of checkboxes (`gui.flow`: as many equal columns
  as the panel's width fits, again on every resize), each manifest `group` under its own silk
  heading. The running row packs Stop or Close before the run's arguments. `extension._options`
  accepts `group` on flags only (a non-empty string). `docs/extensions.md`: `group`, `help`, and
  how the panel lays fields and flags out. AGENTS.md section 2.
- Checked: `tests/test_extension_window.py`: 11 grouped flags wrap into a grid under the row,
  inside the panel, with gaps between columns, at 1400 and 1000 px, and tick into `argv`; a
  run line wider than the panel keeps Stop on it (both fail on `main`); `group` on a non-flag
  and an empty `group` are refused. Screenshots under Xvfb at 1400 and 1000 px. `pytest` with
  Tk on Python 3.12, `ruff check .`. On Windows: no.
- Open: the panel on the dev PC at 100%, 125% and 150% with the settings queue's checkboxes
  (melle62/frametrace-cs2-auto, the settings queue PR). Ready for Melvin.
