-- The first prediction of each strategy version is kept and cannot be changed.
begin;
do $$
declare
    event uuid; snapshot uuid; signal uuid; original public.signal_predictions;
begin
    insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at)
    values ('test', 'prediction', 'AAA', 'T', 'u', now()) returning id into event;
    insert into public.market_snapshots (news_event_id, ticker, price) values (event, 'AAA', 10) returning id into snapshot;

    -- Scored before versions existed: no prediction is invented for it.
    insert into public.signals (news_event_id, market_snapshot_id, ticker, score) values (event, snapshot, 'AAA', 30)
    returning id into signal;
    if exists (select 1 from public.signal_predictions where signal_id = signal) then
        raise exception 'an unversioned signal must not gain a prediction';
    end if;

    update public.signals set strategy_version = 'v1', score = 70, expected_return = 0.01, probability_profit = 0.6,
           analysis = '{"direction": "long", "inputs": {"headline": "T"}, "strategy": {"min_signal_score": 60},
                        "model": {"horizon_days": 5, "assumptions": "text"}}' where id = signal;
    select * into original from public.signal_predictions where signal_id = signal;
    if (original.score, original.direction, original.horizon_days, original.inputs->>'headline',
        original.assumptions->'strategy'->>'min_signal_score', original.assumptions->>'model')
       is distinct from (70::double precision, 'long'::text, 5, 'T'::text, '60'::text, 'text'::text) then
        raise exception 'prediction does not match the signal: %', original;
    end if;

    -- Rescoring, then a new configuration.
    update public.signals set score = 20 where id = signal;
    update public.signals set score = 10, strategy_version = 'v2' where id = signal;
    if (select p from public.signal_predictions p where signal_id = signal and strategy_version = 'v1') is distinct from original
       or (select array_agg(strategy_version || ' ' || score order by id) from public.signal_predictions where signal_id = signal)
          is distinct from array['v1 70', 'v2 10'] then
        raise exception 'an earlier prediction changed';
    end if;
    begin
        update public.signal_predictions set score = 99 where signal_id = signal;
        raise exception 'update was allowed' using errcode = 'assert_failure';
    exception when raise_exception then null;
    end;
end $$;

set local role service_role;
do $$ begin
    delete from public.signal_predictions;
    raise exception 'service role must not delete predictions';
exception when insufficient_privilege then null;
end $$;
rollback;
