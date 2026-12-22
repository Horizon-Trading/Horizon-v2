-- Only earlier, finished signals of the same kind are compared.
begin;
create function pg_temp.add_outcome(name text, category text, direction text, version text, available timestamptz, last_day date, move float8,
                                    sessions int default 5) returns uuid language plpgsql as $$
declare event uuid; signal uuid;
begin
    insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at, event_type)
    values ('alpaca', 'comparable-' || name, name, 'T', 'u', available, category) returning id into event;
    insert into public.signals (news_event_id, ticker, strategy_version, created_at, analysis)
    values (event, name, version, available, jsonb_build_object('direction', direction)) returning id into signal;
    if (select o.event_type is distinct from category from public.signal_outcomes o where o.signal_id = signal) then
        raise exception 'category not recorded for %', name;
    end if;
    update public.signal_outcomes set horizon_sessions = sessions, outcome_date = last_day, return_fraction = move,
        status = case when move is null then 'pending' else 'measured' end where signal_id = signal;
    return signal;
end $$;

do $$
declare
    -- Monday 9 March 2026, 4 pm in New York, just after a clock change.
    chosen uuid := pg_temp.add_outcome('CMPX', 'earnings', 'long', 'cv1', '2026-03-09T20:00:00Z', '2026-03-13', 0.50);
    found jsonb;
begin
    found := public.comparable_outcomes(chosen);
    if (found->>'signals')::int <> 0 or found->'median' <> 'null' then raise exception 'its own outcome was counted: %', found; end if;
    perform pg_temp.add_outcome('CMPA', 'earnings', 'long', 'cv1', '2026-02-02T15:00:00Z', '2026-02-09', -0.02);
    perform pg_temp.add_outcome('CMPB', 'earnings', 'long', 'cv1', '2026-02-03T15:00:00Z', '2026-02-10', 0.01);
    -- Closed at the very moment the chosen signal appeared: known.
    perform pg_temp.add_outcome('CMPC', 'earnings', 'long', 'cv1', '2026-03-02T15:00:00Z', '2026-03-09', 0.04);
    -- Not known yet, or not the same kind.
    perform pg_temp.add_outcome('CMPD', 'earnings', 'long', 'cv1', '2026-03-03T15:00:00Z', '2026-03-10', 0.90);
    perform pg_temp.add_outcome('CMPE', 'earnings', 'long', 'cv1', '2026-03-10T15:00:00Z', '2026-03-17', 0.90);
    perform pg_temp.add_outcome('CMPF', 'earnings', 'long', 'cv1', '2026-02-04T15:00:00Z', null, null);
    perform pg_temp.add_outcome('CMPG', 'financing', 'long', 'cv1', '2026-02-02T15:00:00Z', '2026-02-09', 0.90);
    perform pg_temp.add_outcome('CMPH', 'earnings', 'watch', 'cv1', '2026-02-02T15:00:00Z', '2026-02-09', 0.90);
    perform pg_temp.add_outcome('CMPI', 'earnings', 'long', 'cv2', '2026-02-02T15:00:00Z', '2026-02-09', 0.90);
    perform pg_temp.add_outcome('CMPJ', 'earnings', 'long', 'cv1', '2026-02-02T15:00:00Z', '2026-02-04', 0.90, 3);
    found := public.comparable_outcomes(chosen);
    if (found->>'signals', found->>'median', found->>'lowest', found->>'highest') is distinct from ('3', '0.01', '-0.02', '0.04') then
        raise exception 'wrong group: %', found;
    end if;
    if public.comparable_outcomes(pg_temp.add_outcome('CMPK', 'other', 'long', 'cv1', '2026-04-01T15:00:00Z', null, null)) is not null
       or public.comparable_outcomes(pg_temp.add_outcome('CMPL', null, 'long', 'cv1', '2026-04-01T15:00:00Z', null, null)) is not null
       or public.comparable_outcomes(pg_temp.add_outcome('CMPM', 'earnings', null, 'cv1', '2026-04-01T15:00:00Z', null, null)) is not null
       or public.comparable_outcomes(gen_random_uuid()) is not null then
        raise exception 'an unsupported comparison was made';
    end if;
end $$;
set local role service_role;
select public.comparable_outcomes(gen_random_uuid());
rollback;
