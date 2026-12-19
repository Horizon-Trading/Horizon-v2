-- Resume the news feed after a disconnect and keep a record of every gap.

-- How far the feed is known to be complete. One row, rewritten at most once per
-- heartbeat interval.
create table public.feed_checkpoints (
    feed text primary key,
    complete_through timestamptz not null,
    updated_at timestamptz not null default now()
);

-- open: waiting for backfill. recovered: the provider's history was read in full.
-- unresolved: too old to request, or every attempt failed.
create table public.feed_gaps (
    id bigint generated always as identity primary key,
    feed text not null,
    started_at timestamptz not null,
    ended_at timestamptz not null check (ended_at >= started_at),
    status text not null default 'open' check (status in ('open', 'recovered', 'unresolved')),
    resume_from timestamptz,
    articles_checked integer not null default 0,
    attempts integer not null default 0,
    next_attempt_at timestamptz not null default now(),
    error text,
    created_at timestamptz not null default now(),
    resolved_at timestamptz
);
create index feed_gaps_open_idx on public.feed_gaps(next_attempt_at, id) where status = 'open';

alter table public.feed_checkpoints enable row level security;
alter table public.feed_gaps enable row level security;
revoke all on public.feed_checkpoints, public.feed_gaps from anon, authenticated;
grant select, insert, update on public.feed_checkpoints, public.feed_gaps to service_role;
grant usage, select on sequence public.feed_gaps_id_seq to service_role;

-- Set when an event first arrived through backfill instead of the live feed.
-- Such events are never traded. The first delivery decides, as for received_at.
alter table public.news_events add column recovered boolean not null default false;

create or replace function public.keep_first_receipt() returns trigger
language plpgsql set search_path = public as $$
begin
    new.received_at := old.received_at;
    new.recovered := old.recovered;
    return new;
end $$;
