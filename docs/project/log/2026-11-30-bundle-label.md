# Save a new bundle's one change as its label (#39)

- Why: the 2026-11-30 evening report (app idea 3, PR #37): two of the night's nine bundles had
  no label, so the digest and PR #36 had to name them by setting. The report proposed asking
  for a label before sharing; Melvin chose (2026-11-30) to fill it in when the bundle is made
  instead, with no extra step.
- Changed: `feed.auto_label()`: a bundle with no label, whose runs agree and whose name is one
  change (`msaa_samples 4 → 2`, or one system change), is labelled with that name. The window
  saves it as `user.label` on every run when runs are bundled (`App._open_bundle`, after
  `bundle_rows` and `bundle_many`). A label that equals the row's change still reads as a
  change (Plex Mono, `kind` "settings"); if the rows around it change, it stays as the user's
  name. Not labelled: a bundle the user named, the first row of a benchmark, a bundle of two
  or more changes, and a bundle whose runs differ. Rename with an empty name clears it.
  Docs: AGENTS.md section 2, PRIVACY.md (the label line), `components.md` (Name).
- Checked: `pytest` 167 pass, 14 skip; with `xvfb-run` on Python 3.12 (Tk) 180 pass, 1 skip;
  `ruff check .` clean. New tests: `auto_label` for each case; a label equal to the change
  keeps the change's kind; bundling in the window saves the label and keeps the user's own.
  On Windows: no.
- Open: on the dev PC, drag a run onto a one-change run and check the bundle's label (Rename
  shows it) and that the row still reads in Plex Mono.
