-- A third kind of submission: a finished quick system test of tweaks (frametrace/systest.py,
-- shared by share.py as kind 'systest'). No game and never a CSV: the share function only asks
-- for a CSV for a capture. Postgres named the inline check submissions_kind_check.

alter table public.submissions drop constraint submissions_kind_check;
alter table public.submissions
  add constraint submissions_kind_check check (kind in ('capture', 'comparison', 'systest'));
