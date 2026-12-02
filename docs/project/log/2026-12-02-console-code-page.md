# Read Windows command output in its code page without failing

- Why: the first Auto CS2 Benchmark run on the dev PC (2026-12-02) printed a `UnicodeDecodeError`
  every two seconds. `tasklist` groups digits with byte 0xFF (cp850's no-break space, Swedish
  number format), and Python 3.15 reads command output as UTF-8, so the reader thread failed
  and the extension never saw `cs2.exe` running: it couldn't tell CS2 was up, or close it.
- Changed: `extension._quiet` reads with `errors="replace"` and never returns `None`; the
  tasklist parse is `extension._pids`. The same `errors="replace"` on the other Windows command
  readers, which worked on the dev PC only because its group names and values are ASCII:
  `presentmon.in_perf_log_users` (`whoami /groups`), `sysinfo._run`, `tweaks._run`.
- Checked: a test feeds tasklist lines with 0xFF through `_quiet` and `_pids`; `pytest` and
  `ruff check .` on Python 3.13 and 3.10. On Windows: no.
- Open: rerun `python -m frametrace ext run cs2-auto --runs 5` on the dev PC.
