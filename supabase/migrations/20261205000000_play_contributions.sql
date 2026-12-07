-- Play contributions: opted-in recordings of how people play, to train and
-- evaluate the AI partner. Nothing is recorded or stored without consent.
--
-- ## Who can contribute
--
-- Anybody who has said yes on `#/contribute`: a signed-in account (fully in,
-- `assert_allowed`), or a guest, who gets an ANONYMOUS Supabase user from a
-- separate client in the browser (Turnstile-checked by Supabase Auth). That
-- anonymous user can do nothing else in this database: `assurance_satisfied`
-- refuses anonymous JWTs, and every other write goes through it.
--
-- ## What a recording is
--
-- The level, each frame's six key bits for both characters (base64), the
-- engine version, the outcome and, for Local Play, how many people were at the
-- keyboard. No names, no chat, no video. An online game is stored once per
-- consenting player; `pair_key` (SHA-256 of the shared invite session, the
-- run counter, the level and the run's first ten seconds of keys, the same on
-- both peers) pairs the two copies, and only a game BOTH players sent is
-- usable, because each copy also holds the other player's keys
-- (`play_contributions_usable`).
--
-- ## Withdrawing
--
-- `withdraw_contributions` deletes every recording and the consent row at
-- once. Deleting an account cascades. Consent carries a version: raising
-- `contrib_private.config.consent_version` makes every client ask again before
-- it records another frame.
--
-- ## Budgets
--
-- Per contributor a day and for the whole project a day, read from
-- `contrib_private.config` so they can be tuned without a migration: the free
-- tier's database is 500 MB, and a recording is a few kilobytes.

create schema if not exists contrib_private;
revoke all on schema contrib_private from public, anon, authenticated;

create table if not exists contrib_private.config (
  id              boolean primary key default true check (id),
  consent_version integer not null default 1,
  per_user_daily  integer not null default 300,
  global_daily    integer not null default 5000,
  accepting       boolean not null default true
);
insert into contrib_private.config default values on conflict do nothing;

create table if not exists public.contribution_consents (
  user_id       uuid primary key references auth.users (id) on delete cascade,
  version       integer not null,
  local_players smallint not null check (local_players in (1, 2)),
  consented_at  timestamptz not null default now()
);

create table if not exists public.play_contributions (
  id            bigint generated always as identity primary key,
  user_id       uuid not null references auth.users (id) on delete cascade,
  consent       integer not null,
  kind          text not null check (kind in ('local', 'online')),
  players       smallint check (players in (1, 2)),
  engine        text not null check (char_length(engine) between 1 and 80),
  mode          text not null check (mode in ('adventure', 'puzzle', 'speed')),
  num           integer not null check (num between 1 and 17),
  frames        integer not null check (frames between 1 and 46800),
  inputs        text not null check (octet_length(inputs) <= 62400 and inputs ~ '^[A-Za-z0-9+/]*={0,2}$'),
  commands      jsonb not null default '[]'::jsonb check (jsonb_typeof(commands) = 'array'
                                                          and octet_length(commands::text) <= 20000),
  outcome       text not null check (outcome in ('won', 'died', 'quit')),
  final_hash    text check (char_length(final_hash) <= 80),
  pair_key      text check (pair_key ~ '^[0-9a-f]{64}$'),
  created_at    timestamptz not null default now(),
  check ((kind = 'local') = (players is not null)),
  check ((kind = 'online') = (pair_key is not null))
);
create index if not exists play_contributions_user on public.play_contributions (user_id, created_at desc);
create index if not exists play_contributions_day on public.play_contributions (created_at);
create index if not exists play_contributions_pair on public.play_contributions (pair_key) where pair_key is not null;

alter table public.contribution_consents enable row level security;
alter table public.play_contributions enable row level security;
revoke all on public.contribution_consents from public, anon, authenticated;
revoke all on public.play_contributions from public, anon, authenticated;
-- No policies: nobody reads or writes these tables directly. Everything goes
-- through the functions below, which act only on the caller's own rows.

/** The caller, if they may contribute at all: an anonymous guest, or a fully signed-in account. */
create or replace function contrib_private.contributor()
returns uuid language plpgsql stable security definer set search_path = '' as $$
begin
  if auth.uid() is null then
    raise exception 'Not signed in' using errcode = '42501';
  end if;
  if not coalesce((auth.jwt() ->> 'is_anonymous')::boolean, false) then
    perform public.assert_allowed();
  end if;
  return auth.uid();
end $$;
revoke all on function contrib_private.contributor() from public, anon, authenticated;

create or replace function public.contribution_status()
returns table(consent_version integer, current_version integer, local_players smallint, recordings bigint)
language sql stable security definer set search_path = '' as $$
  select c.version, cfg.consent_version, c.local_players,
         (select count(*) from public.play_contributions p where p.user_id = contrib_private.contributor())
  from contrib_private.config cfg
  left join public.contribution_consents c on c.user_id = contrib_private.contributor()
$$;
revoke all on function public.contribution_status() from public, anon;
grant execute on function public.contribution_status() to authenticated;

create or replace function public.give_contribution_consent(p_version integer, p_local_players integer, p_age_13 boolean)
returns void language plpgsql security definer set search_path = '' as $$
declare me uuid := contrib_private.contributor();
begin
  if p_age_13 is distinct from true then
    raise exception 'Contributors must be 13 or older' using errcode = '22023';
  end if;
  if p_version is distinct from (select consent_version from contrib_private.config) then
    raise exception 'The consent text changed; reload and read it again' using errcode = '22023';
  end if;
  if p_local_players not in (1, 2) then
    raise exception 'Invalid player count' using errcode = '22023';
  end if;
  insert into public.contribution_consents (user_id, version, local_players)
  values (me, p_version, p_local_players)
  on conflict (user_id) do update set version = excluded.version, local_players = excluded.local_players,
                                      consented_at = now();
end $$;
revoke all on function public.give_contribution_consent(integer, integer, boolean) from public, anon;
grant execute on function public.give_contribution_consent(integer, integer, boolean) to authenticated;

create or replace function public.contribute_play(p jsonb)
returns void language plpgsql security definer set search_path = '' as $$
declare
  me uuid := contrib_private.contributor();
  cfg contrib_private.config;
  given public.contribution_consents;
  kind text := p ->> 'kind';
begin
  select * into cfg from contrib_private.config;
  select * into given from public.contribution_consents where user_id = me;
  if given is null or given.version <> cfg.consent_version then
    raise exception 'No current consent' using errcode = '42501';
  end if;
  if not cfg.accepting then
    raise exception 'Not accepting recordings right now' using errcode = '53400';
  end if;
  -- One lock per contributor keeps two tabs from both passing the count.
  perform pg_advisory_xact_lock(hashtextextended('contribute:' || me::text, 0));
  if (select count(*) from public.play_contributions
       where user_id = me and created_at > now() - interval '1 day') >= cfg.per_user_daily
     or (select count(*) from public.play_contributions
          where created_at > now() - interval '1 day') >= cfg.global_daily then
    raise exception 'Please retry later' using errcode = '53400';
  end if;
  insert into public.play_contributions
    (user_id, consent, kind, players, engine, mode, num, frames, inputs, commands, outcome, final_hash, pair_key)
  values (me, given.version, kind,
          case when kind = 'local' then given.local_players end,
          p ->> 'engine', p ->> 'mode', (p ->> 'num')::integer, (p ->> 'frames')::integer, p ->> 'inputs',
          coalesce(p -> 'commands', '[]'::jsonb), p ->> 'outcome', p ->> 'final_hash',
          case when kind = 'online' then p ->> 'pair_key' end);
end $$;
revoke all on function public.contribute_play(jsonb) from public, anon;
grant execute on function public.contribute_play(jsonb) to authenticated;

/** Delete every recording and the consent. Returns how many recordings went. */
create or replace function public.withdraw_contributions()
returns bigint language plpgsql security definer set search_path = '' as $$
declare me uuid := contrib_private.contributor(); n bigint;
begin
  delete from public.play_contributions where user_id = me;
  get diagnostics n = row_count;
  delete from public.contribution_consents where user_id = me;
  return n;
end $$;
revoke all on function public.withdraw_contributions() from public, anon;
grant execute on function public.withdraw_contributions() to authenticated;

-- For training exports (secret key only): local recordings, and online games
-- that both players sent.
create or replace view contrib_private.play_contributions_usable as
  select p.* from public.play_contributions p
  where p.kind = 'local'
     or (select count(distinct q.user_id) from public.play_contributions q where q.pair_key = p.pair_key) >= 2;
revoke all on contrib_private.play_contributions_usable from public, anon, authenticated;
