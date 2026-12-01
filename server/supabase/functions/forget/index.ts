// POST /functions/v1/forget  {"install": "<uuid4>"}
//
// Deletes everything an install shared: its rows and its CSVs. Its contributor keys go on the
// deletions list, so the next export also removes them from the public dataset (the data
// branch and the CSV release assets). Both keys: rows and CSV assets from before 2026-12-01
// carry the old one (common.ts, legacyContributor).
//
// -> {"ok": true, "deleted": n}

import { admin, contributorKeys, readJson, reply, validInstall } from "../_shared/common.ts";

Deno.serve(async (req) => {
  const body = await readJson(req);
  if (body instanceof Response) return body;
  if (!validInstall(body.install)) return reply({ error: "install must be a random UUID (v4)" }, 400);

  const db = admin();
  const keys = await contributorKeys(db, body.install as string);

  const { data: rows, error } = await db
    .from("submissions")
    .select("id, csv_path")
    .in("contributor", keys);
  if (error) return reply({ error: "could not read" }, 500);

  const paths = (rows ?? []).map((r) => r.csv_path).filter((p): p is string => Boolean(p));
  for (let i = 0; i < paths.length; i += 100) {
    await db.storage.from("csv").remove(paths.slice(i, i + 100));
  }
  const { error: delError } = await db.from("submissions").delete().in("contributor", keys);
  if (delError) return reply({ error: "could not delete" }, 500);
  const at = new Date().toISOString();
  const { error: listError } = await db.from("deletions").upsert(
    keys.map((contributor, i) => ({
      contributor,
      deleted_at: at,
      rows_deleted: i === 0 ? rows?.length ?? 0 : 0,
    })),
  );
  if (listError) return reply({ error: "could not list the deletion" }, 500);
  return reply({ ok: true, deleted: rows?.length ?? 0 });
});
