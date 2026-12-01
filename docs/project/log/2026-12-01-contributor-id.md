# Show each install its contributor ID in the rail (#45)

- Why: Melvin's idea (2026-12-01). A contributor should be able to find their own data in
  melle62/frametrace-data, and someone with sharing off should see their ID too, so they can
  check that nothing is published under it. He chose to compute the key in the app (over the
  server sending it back after a first share) and to keep it always visible.
- Changed: the contributor key is now SHA-256(`frametrace-contributor:` + install ID), computed
  by the app (`share.public_key`, `Sharer.contributor`) and the inbox (`common.ts`
  `contributor()`) alike; it was an HMAC with a salt only the database knew. The install ID is
  made at first start instead of the first share, and is never shown. The rail's foot has a
  Contributor ID row under Sharing (`App._contributor_row`): a link that copies the ID and opens
  its page in the dataset, or the contributors list when nothing was sent under it
  (`open_contributor`; the note says the page updates once a day, since a first share shows
  only after the next export). The delete note names the old ID. Server: migration
  `20261201000001_frametrace_contributor_key.sql` (`renames`, `frametrace_move_contributor`);
  `share` moves an install's rows from its old key and checks deletions under both keys;
  `forget` deletes and lists both; `export` returns the renames. The dataset's export
  (melle62/frametrace-data#3) moves renamed files and writes
  `contributors/<key>.md` and `contributors/README.md`. `tools/window_shots.py` uses a fixed
  demo install, so the ID is the same in every image. Docs: PRIVACY.md, `docs/data.md`,
  `components.md` section 42, `server/supabase/README.md`, AGENTS.md section 2 and the Windows
  queue.
- Checked: `pytest`, `ruff check .`; with `xvfb-run` on Python 3.12 (Tk) the window test; the
  foot seen in `tools/window_shots.py` (Linux fonts) dark and light, sharing on and off; the
  key formula checked against Node's WebCrypto (what Deno runs). The export's new pages
  rendered from the real dataset. On Windows: no.
- Open: after both PRs merge, the dataset PR first: apply the migration and deploy `share`,
  `forget` and `export` (Supabase). The dev PC: hover, focus ring and click of the row, the
  README images retaken in Plex. Melvin's own folder `81bdccf7…` moves on his next share; the
  other contributor's (`90c2eafb…`) on theirs.
