-- Usage of the beta, recorded only for people who agreed. An event says what
-- happened and on which day; never which symbol, signal or story.
create table public.usage_consent (
    owner_id uuid primary key references auth.users(id) on delete cascade,
    allowed boolean not null,
    changed_at timestamptz not null default now()
);

create table public.usage_events (
    event_id uuid primary key,  -- random, made by the sender so that a repeat counts once
    owner_id uuid references auth.users(id) on delete cascade,
    kind text not null check (kind in ('sample_opened', 'signal_inspected', 'watchlist_created', 'first_visit', 'returned')),
    day date not null,  -- in New York, like trading days
    created_at timestamptz not null default now(),
    -- The sample is demo traffic: it never belongs to an account.
    check ((kind = 'sample_opened') = (owner_id is null))
);
create unique index usage_events_visit_idx on public.usage_events(owner_id, day) where kind in ('first_visit', 'returned');
create index usage_events_day_idx on public.usage_events(day);
create index usage_events_sample_idx on public.usage_events(created_at) where owner_id is null;
create index usage_events_owner_idx on public.usage_events(owner_id);

create function public.record_usage(event_id uuid, kind text, owner uuid default null) returns void
language plpgsql set search_path = public as $$
declare
    today date := (now() at time zone 'America/New_York')::date;
begin
    if owner is null then
        if (select count(*) from public.usage_events u where u.owner_id is null and u.created_at > now() - interval '1 hour') >= 1000 then return; end if;
    else
        -- The lock keeps an opt-out from being overtaken by an event.
        perform 1 from public.usage_consent c where c.owner_id = owner and c.allowed for share;
        if not found then return; end if;
        if kind = 'visit' then
            kind := case when exists (select 1 from public.usage_events u where u.owner_id = owner and u.kind = 'first_visit' and u.day < today)
                         then 'returned' else 'first_visit' end;
        end if;
    end if;
    insert into public.usage_events(event_id, owner_id, kind, day) values (record_usage.event_id, owner, record_usage.kind, today) on conflict do nothing;
end $$;

-- Saying no also deletes what was recorded.
create function public.set_usage_consent(owner uuid, allowed boolean) returns void
language plpgsql set search_path = public as $$
begin
    insert into public.usage_consent as c(owner_id, allowed) values (owner, set_usage_consent.allowed)
    on conflict (owner_id) do update set allowed = excluded.allowed, changed_at = now() where c.allowed <> excluded.allowed;
    if not set_usage_consent.allowed then delete from public.usage_events where owner_id = owner; end if;
end $$;

-- For the owner of the beta: totals only. Sample visits are counted apart.
create function public.usage_summary(from_day date, to_day date) returns table (metric text, value bigint)
language sql stable set search_path = public as $$
    with events as (select owner_id, kind, day from public.usage_events where day between from_day and to_day),
         people as (select owner_id, count(distinct day) as days from events where owner_id is not null group by owner_id)
    select 'samples opened', count(*) from events where kind = 'sample_opened'
    union all select 'accounts active', count(*) from people
    union all select 'signals inspected', count(*) from events where kind = 'signal_inspected'
    union all select 'watchlists created', count(*) from events where kind = 'watchlist_created'
    union all select 'accounts that returned on another day', count(distinct owner_id) from events where kind = 'returned'
    union all select 'accounts active on 3 or more days', count(*) from people where days >= 3
$$;
revoke execute on function public.record_usage(uuid, text, uuid), public.set_usage_consent(uuid, boolean), public.usage_summary(date, date) from public, anon, authenticated;
grant execute on function public.record_usage(uuid, text, uuid), public.set_usage_consent(uuid, boolean), public.usage_summary(date, date) to service_role;

alter table public.usage_consent enable row level security;
alter table public.usage_events enable row level security;
revoke all on public.usage_consent, public.usage_events from anon, authenticated;
grant select, insert, update on public.usage_consent to service_role;
grant select, insert, delete on public.usage_events to service_role;
