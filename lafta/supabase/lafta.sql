-- Lafta: optional table that records subscription requests from the "اشترك" form.
-- Run once in Supabase (SQL editor), then put the project URL and anon/publishable key in config.js.
-- Visitors can only INSERT. Nobody can read, change or delete rows with the public key:
-- you read them in the Supabase dashboard (Table editor) or with the service key, never from the site.

create table if not exists public.lafta_leads (
  id         bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  plan       text not null check (char_length(plan) between 1 and 10),
  name       text check (char_length(name) <= 80),
  phone      text check (char_length(phone) <= 20),
  fal        text check (char_length(fal) <= 20),
  source     text check (char_length(source) <= 60)
);

alter table public.lafta_leads enable row level security;

revoke all on public.lafta_leads from anon, authenticated;
grant insert (plan, name, phone, fal, source) on public.lafta_leads to anon;

drop policy if exists "visitors can add a request" on public.lafta_leads;
create policy "visitors can add a request" on public.lafta_leads
  for insert to anon
  with check (true);

-- No SELECT, UPDATE or DELETE policy on purpose.
