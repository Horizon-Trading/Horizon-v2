-- Partial fill then cancel, replays, rejection, closing fill and skip reasons.
begin;
create function pg_temp.new_signal(name text) returns uuid language plpgsql as $$
declare event uuid; signal uuid;
begin
    insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at)
    values ('test', 'trace-' || name, name, 'T', 'u', now()) returning id into event;
    insert into public.signals (news_event_id, ticker, score) values (event, name, 70) returning id into signal;
    return signal;
end $$;
create function pg_temp.new_order(signal uuid, ticker text, entry uuid, quantity numeric) returns uuid language sql as $$
    insert into public.orders (signal_id, entry_order_id, client_order_id, ticker, purpose, side, quantity, reason)
    values (signal, entry, gen_random_uuid()::text, ticker, case when entry is null then 'entry' else 'exit' end,
            case when entry is null then 'buy' else 'sell' end, quantity, 'test') returning id;
$$;
create function pg_temp.cash() returns numeric language sql as $$ select coalesce(sum(amount), 0) from public.order_cash_movements $$;

do $$
declare
    t0 constant timestamptz := now();
    before numeric := pg_temp.cash();
    signal uuid := pg_temp.new_signal('TRA'); rejected uuid := pg_temp.new_signal('TRB');
    skipped uuid := pg_temp.new_signal('TRC'); entry uuid; closing uuid; n int;
begin
    entry := pg_temp.new_order(signal, 'TRA', null, 10);
    for replay in 1..2 loop
        perform public.apply_paper_order_state(entry, 'trace-1', 'partially_filled', 4, 100, t0 + interval '1 second');
    end loop;
    if pg_temp.cash() - before <> -400 then raise exception 'cash should fall by 400, once'; end if;
    for replay in 1..2 loop
        perform public.apply_paper_order_state(entry, 'trace-1', 'canceled', 4, 100, t0 + interval '2 seconds');
    end loop;
    if (select quantity from public.positions where entry_order_id = entry) <> 4 or pg_temp.cash() - before <> -400 then
        raise exception 'cancelling must leave exactly the filled quantity open';
    end if;

    closing := pg_temp.new_order(signal, 'TRA', entry, 4);
    perform public.apply_paper_order_state(closing, 'trace-2', 'filled', 4, 110, t0 + interval '3 seconds');
    if (select quantity from public.positions where entry_order_id = entry) <> 0 or pg_temp.cash() - before <> 40 then
        raise exception 'closing fill is wrong';
    end if;
    if (select array_agg(status || ' ' || filled_quantity order by id) from public.order_events where order_id = entry)
       is distinct from array['pending_submit 0', 'partially_filled 4', 'canceled 4'] then
        raise exception 'order lifecycle is wrong';
    end if;

    entry := pg_temp.new_order(rejected, 'TRB', null, 1);
    perform public.apply_paper_order_state(entry, 'trace-3', 'rejected', 0, null, t0);
    if not (select exposure_closed from public.orders where id = entry)
       or exists (select 1 from public.positions where entry_order_id = entry) then
        raise exception 'a rejected order must leave no exposure';
    end if;

    -- Bulk reasons cover only signals with neither an order nor a reason.
    perform public.record_trade_skips('market_closed', now() - interval '1 minute');
    perform public.record_trade_skips('trading_disabled', now() - interval '1 minute');
    if (select reason from public.trade_skips where signal_id = skipped) <> 'market_closed'
       or exists (select 1 from public.trade_skips where signal_id in (signal, rejected)) then
        raise exception 'skip reasons are wrong';
    end if;
end $$;
rollback;
