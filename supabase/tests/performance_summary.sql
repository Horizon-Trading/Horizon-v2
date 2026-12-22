-- For the same filters, the summary must equal the sum of its detail records.
begin;
do $$
declare
    -- 30 minutes before and after midnight in New York on 2 March 2030.
    before_day constant timestamptz := '2030-03-02T04:30:00Z';
    in_day constant timestamptz := '2030-03-02T05:30:00Z';
    summary jsonb; event uuid; signal uuid; entry uuid; item record; chosen text; total record;
begin
    for item in select * from (values ('PA', 'v1', in_day, 20), ('PB', 'v2', in_day, -10), ('PC', null, in_day, 5),
                                      ('PD', 'v1', before_day, 99)) t(ticker, version, at, net) loop
        insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at)
        values ('alpaca', 'perf-' || item.ticker, item.ticker, 'T', 'u', now()) returning id into event;
        insert into public.signals (news_event_id, ticker, strategy_version, created_at, analysis)
        values (event, item.ticker, item.version, item.at, '{"direction": "long"}') returning id into signal;
        insert into public.orders (signal_id, client_order_id, ticker, purpose, side, quantity, filled_quantity, filled_avg_price,
                                   reason, exposure_closed, strategy_version, fee, fee_source, broker_updated_at)
        values (signal, 'perf-' || item.ticker, item.ticker, 'entry', 'buy', 1, 1, 10, 'test', true, item.version, 1, 'modeled', item.at)
        returning id into entry;
        insert into public.positions (entry_order_id, ticker, quantity, avg_entry_price, realized_pnl, fees, fees_known, opened_at, closed_at)
        values (entry, item.ticker, 0, 10, item.net + 1, 1, true, item.at, item.at);
    end loop;
    insert into public.portfolio_snapshots (captured_at, equity, cash, buying_power, trading_enabled, broker_positions)
    values (before_day, 1, 1, 1, false, '[]'), (in_day, 2, 2, 2, false, '[]'), (in_day + interval '1 hour', 3, 3, 3, false, '[]');
    insert into public.account_cash_flows (id, kind, occurred_on, amount) values ('perf', 'CSD', '2030-03-02', 5);

    foreach chosen in array array['v1', 'v2', 'unversioned', 'other', null] loop
        summary := public.performance_summary('2030-03-02', '2030-03-02', chosen);
        select count(*) as trades, coalesce(sum(net_pnl), 0) as net into total
            from public.performance_trades('2030-03-02', '2030-03-02', chosen, 100, 0);
        if (summary->'trades'->>'closed_trades')::int <> total.trades or (summary->'trades'->>'closed_net_pnl')::numeric <> total.net then
            raise exception 'trades do not reconcile for %: % and %', chosen, summary, total;
        end if;
        if (select coalesce(sum((g->>'signals')::int), 0) from jsonb_array_elements(summary->'signals') g)
           <> (select count(*) from public.performance_signals('2030-03-02', '2030-03-02', chosen, 100, 0)) then
            raise exception 'signals do not reconcile for %: %', chosen, summary;
        end if;
        if summary->'versions' <> '["unversioned", "v1", "v2"]' then raise exception 'versions: %', summary; end if;
    end loop;
    if (summary->'trades'->>'closed_trades')::int <> 3 or (summary->'trades'->>'closed_net_pnl')::numeric <> 15 then
        raise exception 'the period must follow New York days: %', summary;
    end if;
    if jsonb_array_length(summary->'days') <> 1 or (summary->'days'->0->>'equity')::numeric <> 3
       or summary->'days'->0->>'trading_day' <> '2030-03-02' or jsonb_array_length(summary->'flows') <> 1 then
        raise exception 'expected the last snapshot of the day: %', summary;
    end if;
    if (select sum((f->>'amount')::numeric) from jsonb_array_elements(summary->'fees') f
        where f->>'trading_day' = '2030-03-02') < 4 then
        raise exception 'earlier fees must count from the first day: %', summary;
    end if;
    if has_function_privilege('anon', 'public.performance_summary(date, date, text)', 'execute')
       or not has_function_privilege('service_role', 'public.performance_summary(date, date, text)', 'execute') then
        raise exception 'only the server may read performance';
    end if;
end $$;

-- The server role must be able to run every step.
set local role service_role;
select public.performance_summary('2030-03-01', '2030-03-02') is not null;
rollback;
