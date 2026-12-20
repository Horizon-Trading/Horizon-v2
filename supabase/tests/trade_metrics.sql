-- Closed net results of +20, -10 and 0, plus a partly closed position.
begin;
do $$
declare
    event uuid; signal uuid; entry uuid; net numeric; before jsonb := public.portfolio_trade_stats(); after jsonb;
begin
    foreach net in array array[20, -10, 0, null] loop
        insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at)
        values ('test', 'metric-' || coalesce(net::text, 'open'), 'MET', 'T', 'u', now()) returning id into event;
        insert into public.signals (news_event_id, ticker) values (event, 'MET') returning id into signal;
        insert into public.orders (signal_id, client_order_id, ticker, purpose, side, quantity, reason, exposure_closed)
        values (signal, 'metric-' || coalesce(net::text, 'open'), 'MET', 'entry', 'buy', 1, 'test', true) returning id into entry;
        insert into public.positions (entry_order_id, ticker, quantity, avg_entry_price, realized_pnl, fees, fees_known, opened_at)
        values (entry, 'MET', 1, 10, 7, 2, true, now());
        if net is not null then
            update public.positions set quantity = 0, realized_pnl = net + 2, closed_at = now(), fees_known = net <> 0
            where entry_order_id = entry;
        end if;
    end loop;
    after := public.portfolio_trade_stats();
    if exists (
        select 1 from jsonb_each_text('{"closed_trades": 3, "winning_trades": 1, "closed_net_pnl": 10, "net_gains": 20,
            "net_losses": 10, "closed_gross_pnl": 16, "realized_pnl": 23, "trades_without_fees": 1}') expected
        where (after->>expected.key)::numeric - (before->>expected.key)::numeric <> expected.value::numeric
    ) then
        raise exception 'unexpected totals: % then %', before, after;
    end if;
    delete from public.positions where ticker = 'MET';
    if public.portfolio_trade_stats() <> before then raise exception 'removing positions must restore the totals'; end if;
end $$;
rollback;
