-- What the price did after each eligible signal, whether or not it was traded.
-- Eligible: live Alpaca news scored under a recorded strategy version.
--
-- The reference price is the opening price of the first session that opens after
-- the signal was available. The outcome is the closing price of session number
-- horizon_sessions, counting the reference session as the first.
create table public.signal_outcomes (
    signal_id uuid primary key references public.signals(id) on delete cascade,
    strategy_version text not null,
    direction text,
    available_at timestamptz not null,
    horizon_sessions integer not null default 5 check (horizon_sessions between 1 and 30),
    status text not null default 'pending' check (status in ('pending', 'measured', 'missing_price')),
    reference_date date,
    reference_price numeric check (reference_price > 0),
    outcome_date date,
    outcome_price numeric check (outcome_price > 0),
    return_fraction double precision,
    attempts integer not null default 0,
    next_check_at timestamptz not null,
    measured_at timestamptz,
    check ((status = 'measured') = (return_fraction is not null))
);
create index signal_outcomes_pending_idx on public.signal_outcomes(next_check_at, signal_id) where status = 'pending';
create index signal_outcomes_available_idx on public.signal_outcomes(available_at);
alter table public.signal_outcomes enable row level security;
revoke all on public.signal_outcomes from anon, authenticated;
grant select, insert, update on public.signal_outcomes to service_role;

-- Only new signals: rescoring an old one is not a new prediction to measure.
create function public.track_signal_outcome() returns trigger
language plpgsql set search_path = public as $$
begin
    insert into public.signal_outcomes(signal_id, strategy_version, direction, available_at, next_check_at)
    select new.id, new.strategy_version, new.analysis->>'direction', new.created_at, new.created_at + interval '5 days'
    from public.news_events e
    where e.id = new.news_event_id and e.provider = 'alpaca' and e.source is distinct from 'test' and not e.recovered
    on conflict (signal_id) do nothing;
    return null;
end $$;
revoke execute on function public.track_signal_outcome() from public, anon, authenticated;
create trigger signals_track_outcome after insert on public.signals
for each row when (new.strategy_version is not null) execute function public.track_signal_outcome();

-- Counts and sums for one period. Every eligible signal is in exactly one group.
create function public.signal_outcome_groups(from_time timestamptz, to_time timestamptz, version text default null)
returns table (status text, direction text, traded boolean, signals bigint, gains bigint, return_sum double precision)
language sql stable security invoker set search_path = public as $$
    select o.status, coalesce(o.direction, 'unknown'),
           exists (select 1 from public.orders t where t.signal_id = o.signal_id and t.purpose = 'entry' and t.filled_quantity > 0),
           count(*), count(*) filter (where o.return_fraction > 0), sum(o.return_fraction)
    from public.signal_outcomes o
    where o.available_at >= from_time and o.available_at < to_time and (version is null or o.strategy_version = version)
    group by 1, 2, 3;
$$;
revoke execute on function public.signal_outcome_groups(timestamptz, timestamptz, text) from public, anon, authenticated;
grant execute on function public.signal_outcome_groups(timestamptz, timestamptz, text) to service_role;
