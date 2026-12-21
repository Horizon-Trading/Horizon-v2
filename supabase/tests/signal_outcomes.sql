-- Which signals are measured, and that group counts cover all of them once.
begin;
create function pg_temp.add_signal(name text, provider text, recovered boolean, version text) returns uuid language plpgsql as $$
declare event uuid; signal uuid;
begin
    insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at, recovered)
    values (provider, 'outcome-' || name, name, 'T', 'u', now(), recovered) returning id into event;
    insert into public.signals (news_event_id, ticker, score, strategy_version, analysis)
    values (event, name, 70, version, '{"direction": "long"}') returning id into signal;
    return signal;
end $$;

do $$
declare
    traded_id uuid := pg_temp.add_signal('OUTA', 'alpaca', false, 'outcome-v1');
    skipped_id uuid := pg_temp.add_signal('OUTB', 'alpaca', false, 'outcome-v1');
    pending_id uuid := pg_temp.add_signal('OUTC', 'alpaca', false, 'outcome-v1');
    missing_id uuid := pg_temp.add_signal('OUTD', 'alpaca', false, 'outcome-v1');
    late_id uuid := pg_temp.add_signal('OUTE', 'alpaca', true, 'outcome-v1');
    seed_id uuid := pg_temp.add_signal('OUTF', 'seed', false, 'outcome-v1');
    old_id uuid := pg_temp.add_signal('OUTG', 'alpaca', false, null);
    g record;
begin
    if exists (select 1 from public.signal_outcomes where signal_id in (late_id, seed_id, old_id)) then
        raise exception 'an ineligible signal is being measured';
    end if;
    update public.signals set strategy_version = 'outcome-v2' where id = old_id;
    if exists (select 1 from public.signal_outcomes where signal_id = old_id) then
        raise exception 'rescoring must not start a new measurement';
    end if;
    update public.signal_outcomes set status = 'measured', return_fraction = 0.02 where signal_id = traded_id;
    update public.signal_outcomes set status = 'measured', return_fraction = -0.01 where signal_id = skipped_id;
    update public.signal_outcomes set status = 'missing_price' where signal_id = missing_id;
    insert into public.orders (signal_id, client_order_id, ticker, purpose, side, quantity, filled_quantity, filled_avg_price, reason)
    values (traded_id, 'outcome-order', 'OUTA', 'entry', 'buy', 1, 1, 10, 'test');

    select sum(signals) as total, sum(signals) filter (where status = 'measured' and o.traded) as measured_traded,
           sum(signals) filter (where status = 'measured' and not o.traded) as measured_skipped,
           sum(signals) filter (where status = 'pending') as pending, sum(signals) filter (where status = 'missing_price') as missing,
           sum(gains) as gains, sum(return_sum) as returns
    into g from public.signal_outcome_groups(now() - interval '1 hour', now() + interval '1 hour', 'outcome-v1') o;
    if (g.total, g.measured_traded, g.measured_skipped, g.pending, g.missing, g.gains) is distinct from
       (4::numeric, 1::numeric, 1::numeric, 1::numeric, 1::numeric, 1::numeric) or abs(g.returns - 0.01) > 1e-9 then
        raise exception 'groups do not cover the signals once: %', g;
    end if;
    begin
        update public.signal_outcomes set status = 'measured' where signal_id = pending_id;
        raise exception 'measured without a return was allowed' using errcode = 'assert_failure';
    exception when check_violation then null;
    end;
end $$;
rollback;
