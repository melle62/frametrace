-- The contributor key the app can compute itself (2026-12-01).
--
-- Until now the key was an HMAC of the install ID with config.contributor_salt, so only the
-- server knew it. Frametrace now shows each install its contributor ID in the window, with
-- sharing on or off, so people can find their own data in the public dataset, or see that
-- nothing is there. The key is now SHA-256 of "frametrace-contributor:" and the install ID
-- (lower case), which the app computes too (share.public_key). The install ID is 122 random
-- bits and stays on the PC, so the key still can't be turned back into it.
--
-- Rows shared under the old key move to the new one the first time their install shares
-- again (frametrace_move_contributor, called by the share function). Each move is recorded in
-- renames, which the export reads to move the files in the public dataset. Forget deletes
-- under both keys. The salt stays in config: it computes the old key for those two jobs.

comment on column public.submissions.contributor is
  'SHA-256 of "frametrace-contributor:" || install ID (before 2026-12-01: HMAC with the salt)';
comment on column public.deletions.contributor is
  'a deleted install''s key, new or old form; the export removes its files and CSV assets';

create table public.renames (
  old_key text primary key check (old_key ~ '^[0-9a-f]{64}$'),
  new_key text not null check (new_key ~ '^[0-9a-f]{64}$'),
  renamed_at timestamptz not null default now()
);

alter table public.renames enable row level security;
revoke all on public.renames from anon, authenticated;

-- Moves an install's rows from its old key to its new one; records the move when there was
-- anything to move. Returns how many rows moved. One statement each, in one transaction, so
-- the export never sees a move without its rows or rows without their move.
create or replace function public.frametrace_move_contributor(p_old text, p_new text)
returns int
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_moved int;
begin
  if p_old !~ '^[0-9a-f]{64}$' or p_new !~ '^[0-9a-f]{64}$' or p_old = p_new then
    return 0;
  end if;
  update public.submissions set contributor = p_new where contributor = p_old;
  get diagnostics v_moved = row_count;
  if v_moved > 0 then
    insert into public.renames (old_key, new_key) values (p_old, p_new)
    on conflict (old_key) do nothing;
  end if;
  return v_moved;
end;
$$;

revoke all on function public.frametrace_move_contributor(text, text)
  from public, anon, authenticated;
grant execute on function public.frametrace_move_contributor(text, text) to service_role;
