# One time-left bar while recording

- Why: Melvin's request. A capture animated time left in three places (the top bar, a bar in
  the summary box and a sweep across the scope). Only the top bar stays.
- Changed: `gui.py` drops the summary box's `rec_progress` bar; `update_recording()` shows a
  static scope message instead of a sweep. `instruments.Scope` loses `recording()` and its
  sweep. `components.md` (state patterns, progress bar), the design `SKILL.md` and `tokens.md`
  describe the recording and analyzing states without the sweep.
- Checked: `pytest` 153 pass, 8 skip; `ruff check .` clean. On Windows: no.
- Open: look at a fixed and a manual capture on Windows (dark and light).
