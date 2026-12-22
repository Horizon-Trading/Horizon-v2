-- How earlier signals of the same kind turned out.

alter table public.signal_outcomes add column event_type text;
-- Signals recorded before this migration get the category their news has now.
update public.signal_outcomes o set event_type = e.event_type
from public.signals s join public.news_events e on e.id = s.news_event_id
where s.id = o.signal_id and e.event_type is not null;

create or replace function public.track_signal_outcome() returns trigger
language plpgsql set search_path = public as $$
begin
    insert into public.signal_outcomes(signal_id, strategy_version, event_type, direction, available_at, next_check_at)
    select new.id, new.strategy_version, e.event_type, new.analysis->>'direction', new.created_at, new.created_at + interval '5 days'
    from public.news_events e
    where e.id = new.news_event_id and e.provider = 'alpaca' and e.source is distinct from 'test' and not e.recovered
    on conflict (signal_id) do nothing;
    return null;
end $$;

create index signal_outcomes_comparable_idx on public.signal_outcomes(strategy_version, event_type, direction, horizon_sessions, available_at)
    include (outcome_date, return_fraction) where status = 'measured';

-- Only outcomes that were already known when the selected signal became
-- available: its own outcome and anything later cannot be included. Null when
-- there is nothing to compare by: a missing category or direction, or "other",
-- which groups unrelated news.
create function public.comparable_outcomes(selected uuid) returns jsonb
language sql stable security invoker set search_path = public as $$
    select (
        select jsonb_build_object('strategy_version', s.strategy_version, 'event_type', s.event_type, 'direction', s.direction,
            'horizon_sessions', s.horizon_sessions, 'signals', count(*),
            'median', percentile_cont(0.5) within group (order by p.return_fraction), 'lowest', min(p.return_fraction), 'highest', max(p.return_fraction))
        from public.signal_outcomes p
        where p.status = 'measured' and p.strategy_version = s.strategy_version and p.event_type = s.event_type
          and p.direction = s.direction and p.horizon_sessions = s.horizon_sessions and p.available_at < s.available_at
          and (p.outcome_date + time '16:00') at time zone 'America/New_York' <= s.available_at)
    from public.signal_outcomes s
    where s.signal_id = selected and s.event_type <> 'other' and s.direction is not null;
$$;
revoke execute on function public.comparable_outcomes(uuid) from public, anon, authenticated;
grant execute on function public.comparable_outcomes(uuid) to service_role;
