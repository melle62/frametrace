# docs/project/log/: one entry per PR

Every PR, by any AI, adds one file here: `<YYYY-MM-DD>-<branch slug>.md` (for
`feature/skill-frametrace-cs2-20261130` on 2026-11-30: `2026-11-30-skill-frametrace-cs2.md`).
One file per PR means PRs that are open at the same time never conflict over a shared log.

```
# <PR title> (#<number> once known)

- Why: one or two lines (whose idea, what it fixes).
- Changed: the files or behaviour, briefly.
- Checked: tests, data commit, on Windows yes/no.
- Open: what is left, or "nothing".
```

Claude's report work (`bots/claude.md`, section 2) folds the entries of merged PRs into
`docs/project/handover.md` each day. Entries stay here as the history.
