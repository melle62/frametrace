-- The daily release: the inbox starts the dataset's export on time and, once the export has
-- published the data branch, wakes Ari's "Frametrace data ready" routine on Grok Bot, which
-- runs the Bots' daily chain on fresh data. GitHub's own schedules started the export 8-11
-- hours late every day (2026-11-30: 11:55 and 15:29 UTC instead of 02:23 and 04:17).
--
--   02:23 UTC  pg_cron -> frametrace_daily_release() -> workflow_dispatch of export.yml
--   03:23 UTC  the same again, skipped when the day's release already finished
--   export.py  -> export function, action "done" -> frametrace_release_done():
--              records the run in `releases`, wakes Ari once a day, and starts frametrace's
--              aggregate workflow after the day's first release
--
-- Secrets live only in Vault (none in a table, a function or this file):
--   github_actions_token  fine-grained GitHub token: Actions read and write on
--                         melle62/frametrace-data and melle62/frametrace (dispatch only)
--   ari_webhook_url       the webhook URL of Ari's "Frametrace data ready" routine
--   ari_webhook_key       its key, sent as a Bearer token
-- A missing secret makes that step a no-op (logged), so this can be deployed before them.
--
-- Force a release from SQL (Claude sessions can't dispatch through GitHub's API):
--   select public.frametrace_dispatch('melle62/frametrace-data', 'export.yml',
--                                     '{"notify": "always"}');   -- or "test", "none"
-- See what happened: select * from public.releases order by id desc limit 5;
-- and the HTTP replies (kept about 6 hours): select * from net._http_response
-- where id in (<ari_request>, <aggregate_request>);

create extension if not exists pg_cron with schema pg_catalog;

-- One row per export run that reported back.
create table if not exists public.releases (
  id bigint generated always as identity primary key,
  finished_at timestamptz not null default now(),
  run_url text,
  event text,                -- GitHub event: workflow_dispatch, schedule, push
  notify text not null check (notify in ('daily', 'always', 'test', 'none')),
  pulled int,                -- submissions this run exported
  acked int,
  pushed boolean,            -- false: nothing new, the data branch didn't change
  stats jsonb,               -- the data branch's stats.json
  ari text,                  -- sent / already today / not set up / off
  ari_request bigint,        -- pg_net request ids; replies in net._http_response
  aggregate_request bigint
);
create index if not exists releases_finished on public.releases (finished_at);
alter table public.releases enable row level security;
revoke all on public.releases from anon, authenticated;

-- A secret from Vault, null when it isn't stored.
create or replace function public.frametrace_secret(p_name text)
returns text
language sql
stable
security definer
set search_path = ''
as $$
  select decrypted_secret from vault.decrypted_secrets where name = p_name limit 1;
$$;

-- Start a GitHub Actions workflow on main. Returns the pg_net request id (null: no token).
create or replace function public.frametrace_dispatch(
  p_repo text,
  p_workflow text,
  p_inputs jsonb default '{}'::jsonb
)
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_token text := public.frametrace_secret('github_actions_token');
begin
  if v_token is null then
    raise log 'frametrace_dispatch: no github_actions_token in Vault, % not started', p_workflow;
    return null;
  end if;
  return net.http_post(
    url := format('https://api.github.com/repos/%s/actions/workflows/%s/dispatches',
                  p_repo, p_workflow),
    body := jsonb_build_object('ref', 'main', 'inputs', coalesce(p_inputs, '{}'::jsonb)),
    headers := jsonb_build_object(
      'Authorization', 'Bearer ' || v_token,
      'Accept', 'application/vnd.github+json',
      'X-GitHub-Api-Version', '2022-11-28',
      'User-Agent', 'frametrace-inbox',
      'Content-Type', 'application/json'
    ),
    timeout_milliseconds := 15000
  );
end;
$$;

-- The scheduled start: the export, unless today's daily release already finished. Sends no
-- inputs, so the workflow's default (notify: daily) applies.
create or replace function public.frametrace_daily_release()
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
begin
  if exists (
    select 1 from public.releases
    where notify = 'daily' and finished_at >= date_trunc('day', now(), 'UTC')
  ) then
    return null;
  end if;
  return public.frametrace_dispatch('melle62/frametrace-data', 'export.yml');
end;
$$;

-- Called by the export function when a run has published the data branch (action "done").
-- p: notify, run, event, pulled, acked, pushed, stats, and ari (the JSON body for Ari's
-- webhook, built by the function). Returns {release, ari, aggregate}.
create or replace function public.frametrace_release_done(p jsonb)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_mode text := coalesce(p ->> 'notify', 'none');
  v_today timestamptz := date_trunc('day', now(), 'UTC');
  v_url text;
  v_key text;
  v_ari text;
  v_ari_id bigint;
  v_agg_id bigint;
  v_id bigint;
begin
  if v_mode not in ('daily', 'always', 'test', 'none') then
    v_mode := 'none';
  end if;
  perform pg_advisory_xact_lock(hashtext('frametrace_release'));

  if v_mode = 'none' then
    v_ari := 'off';
  elsif v_mode = 'daily' and exists (
    select 1 from public.releases
    where notify = 'daily' and ari = 'sent' and finished_at >= v_today
  ) then
    v_ari := 'already today';
  else
    v_url := public.frametrace_secret('ari_webhook_url');
    v_key := public.frametrace_secret('ari_webhook_key');
    if v_url is null or v_key is null then
      v_ari := 'not set up';
    else
      v_ari_id := net.http_post(
        url := v_url,
        body := coalesce(p -> 'ari', '{}'::jsonb),
        headers := jsonb_build_object(
          'Authorization', 'Bearer ' || v_key,
          'Content-Type', 'application/json'
        ),
        timeout_milliseconds := 15000
      );
      v_ari := 'sent';
    end if;
  end if;

  if v_mode = 'daily' and not exists (
    select 1 from public.releases
    where aggregate_request is not null and finished_at >= v_today
  ) then
    v_agg_id := public.frametrace_dispatch('melle62/frametrace', 'aggregate.yml');
  end if;

  insert into public.releases
    (run_url, event, notify, pulled, acked, pushed, stats, ari, ari_request, aggregate_request)
  values (
    left(p ->> 'run', 200),
    left(p ->> 'event', 40),
    v_mode,
    case when jsonb_typeof(p -> 'pulled') = 'number' then (p ->> 'pulled')::int end,
    case when jsonb_typeof(p -> 'acked') = 'number' then (p ->> 'acked')::int end,
    case when jsonb_typeof(p -> 'pushed') = 'boolean' then (p ->> 'pushed')::boolean end,
    case when jsonb_typeof(p -> 'stats') = 'object' then p -> 'stats' end,
    v_ari,
    v_ari_id,
    v_agg_id
  )
  returning id into v_id;

  return jsonb_build_object('release', v_id, 'ari', v_ari, 'aggregate', v_agg_id is not null);
end;
$$;

-- Only the owner (postgres: pg_cron, SQL sessions) runs these. The export function calls
-- frametrace_release_done with the service role; nothing else is reachable through the API.
revoke all on function public.frametrace_secret(text)
  from public, anon, authenticated, service_role;
revoke all on function public.frametrace_dispatch(text, text, jsonb)
  from public, anon, authenticated, service_role;
revoke all on function public.frametrace_daily_release()
  from public, anon, authenticated, service_role;
revoke all on function public.frametrace_release_done(jsonb) from public, anon, authenticated;
grant execute on function public.frametrace_release_done(jsonb) to service_role;

-- 02:23 UTC, and a retry an hour later (a no-op once the day's release finished).
select cron.schedule('frametrace-export', '23 2 * * *', 'select public.frametrace_daily_release()');
select cron.schedule('frametrace-export-retry', '23 3 * * *',
                     'select public.frametrace_daily_release()');
