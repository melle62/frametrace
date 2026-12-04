# Extension options: a list the user adds to (#67)

- Why: Melvin (2026-12-04) wants Auto CS2 Benchmark to run any Workshop benchmark map a user
  adds by its ID and name, kept in a list (first: Angel's CS2 FPS BENCHMARK DUST2, checked by
  hand on the dev PC: it starts and ends by itself, and CS2 prints its report at the end).
  Manifest options were fixed lists, so the window needed a list the user can add to.
- Changed: a manifest `choice` may have `add` (`label`, `title`, `prompt`): the window shows
  its list (never a segmented control), Add (ghost) and, while one of the user's own is picked,
  Remove. Add asks in the text dialog (primary button `Add`); `extension.add_choice` passes the
  text to the extension's optional `add_choice(look, arg, text)`, which returns the choice or
  says what's wrong (shown above the prompt, the dialog asks again with the text kept). The
  user's choices live in `settings.json` `ext_choices`; `extension.argv_for(options, values,
  added)` runs a choice removed since as the default. `TextDialog.ask` takes `action`.
  `docs/extensions.md` ("A list the user adds to"), `components.md` section 52 and 39,
  AGENTS.md section 2.
- Checked: `tests/test_extension_window.py` (manifest checks, `argv_for` with added choices,
  `add_choice` with and without the hook, and the window: add with a wrong text then a right
  one, pick the built-in choice, remove). `pytest` with Tk (Linux, Xvfb, Python 3.12): 325
  passed, 8 skipped; `tests/test_tweaks_window.py` was left out because it kills the test
  process in this cloud sandbox, on `main` too. `ruff check .`. The panel and the dialog seen
  in dark and light through a screenshot of the demo window with Auto CS2 Benchmark installed
  (fallback fonts). On Windows: no.
- Review (Claude work, 2026-12-04): a choice whose label is already in the list for another
  value is refused in the dialog (`extension.with_choice`, tested): the window's list picks by
  label, so two entries with one label ran the wrong map.
- Not checked on Windows: Add map, the dialog and Remove on the dev PC at 100% and 125%; a
  choice added, Frametrace restarted, the choice still picked.
- Open: Auto CS2 Benchmark 0.6.0 (melle62/frametrace-cs2-auto, feature/map-library) uses it;
  its Market entry is updated after both merge. Ready for Melvin.
