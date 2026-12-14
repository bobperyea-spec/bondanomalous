-- Applied to the Oasis19 Supabase project (qcsnxchphbtgumdazbpq) on 2026-12-14 as migration "bondanomalous_comments".
create table public.bondanomalous_comments (
  id bigint generated always as identity primary key,
  post_id integer not null,
  name text not null check (char_length(name) between 1 and 40),
  body text not null check (char_length(body) between 2 and 1500),
  status text not null default 'pending' check (status in ('pending','approved','spam','deleted')),
  reason text,
  ip_hash text,
  mod_token text unique,
  created_at timestamptz not null default now(),
  decided_at timestamptz
);
create index bondanomalous_comments_post_idx on public.bondanomalous_comments (post_id, created_at) where status = 'approved';
create index bondanomalous_comments_ip_idx on public.bondanomalous_comments (ip_hash, created_at);
alter table public.bondanomalous_comments enable row level security;
revoke all on public.bondanomalous_comments from anon, authenticated;
grant select (id, post_id, name, body, created_at, status) on public.bondanomalous_comments to anon, authenticated;
create policy "public reads approved bondanomalous comments" on public.bondanomalous_comments
  for select to anon, authenticated using (status = 'approved');
create or replace function public.bondanomalous_comment_counts()
returns table (post_id integer, n integer)
language sql stable security invoker set search_path = public
as $$ select post_id, count(*)::int from public.bondanomalous_comments where status = 'approved' group by post_id $$;
grant execute on function public.bondanomalous_comment_counts() to anon, authenticated;
