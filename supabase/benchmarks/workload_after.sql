-- One hour at the optimized cadence: idle recovery every 300 s, trading
-- every 30 s, heartbeats every 300 s, a portfolio snapshot every 300 s
-- during market hours (history only on change), one visible dashboard tab
-- polling every 60 s (readiness shares the API cache).
do $$
declare cutoff timestamptz := (select max(created_at) - interval '15 minutes' from public.signals);
declare rc text := 'id,provider,ticker,title,event_type,published_at,snapshot_attempts,next_snapshot_attempt_at,'
                   'signal_attempts,awaiting_snapshot,awaiting_signal';
begin
    for cycle in 1..120 loop  -- 30 s ticks
        if cycle % 10 = 1 then  -- every 300 s
            perform json_agg(t) from (select id, provider, ticker, title, event_type, published_at, snapshot_attempts,
                next_snapshot_attempt_at, signal_attempts, awaiting_snapshot, awaiting_signal
                from public.pending_snapshot_events(20)) t;
            perform json_agg(t) from (select id, provider, ticker, title, event_type, published_at, snapshot_attempts,
                next_snapshot_attempt_at, signal_attempts, awaiting_snapshot, awaiting_signal
                from public.pending_signal_events(20)) t;
            perform json_agg(t) from (select m.id, m.ticker, m.captured_at, m.feature_attempts
                from public.market_snapshots m where m.awaiting_features and m.feature_attempts < 3
                  and m.next_feature_attempt_at <= now() order by m.next_feature_attempt_at, m.id limit 20) t;
            insert into public.worker_status(component, status, updated_at) values ('recovery', 'ok', now()), ('paper_trader', 'ok', now())
                on conflict (component) do update set status = excluded.status, updated_at = excluded.updated_at;
            insert into public.portfolio_snapshots(equity, cash, buying_power, trading_enabled, broker_positions)
            select equity, cash, buying_power, trading_enabled, broker_positions
            from public.portfolio_snapshots order by captured_at desc limit 1;
        end if;
        -- trading cycle
        perform json_agg(t) from (select id, signal_id, entry_order_id, client_order_id, broker_order_id, ticker, purpose,
            side, quantity, limit_price, status, filled_quantity, filled_avg_price, exposure_closed, submission_attempts, error
            from public.orders where not exposure_closed order by created_at, id limit 500) t;
        perform json_agg(t) from (select entry_order_id, ticker, quantity, avg_entry_price, opened_at
            from public.positions where quantity > 0) t;
        perform json_agg(t) from (select id, signal_id, status, broker_order_id, ticker
            from public.orders where purpose = 'entry' and not exposure_closed) t;
        perform json_agg(t) from (select s.id, s.ticker, s.score, s.probability_profit, s.expected_return, s.model_version,
            s.created_at, s.analysis->>'direction' d,
            (select jsonb_build_object('provider', n.provider, 'source', n.source, 'published_at', n.published_at)
             from public.news_events n where n.id = s.news_event_id) e,
            (select jsonb_build_object('price_observed_at', m.price_observed_at) from public.market_snapshots m
             where m.id = s.market_snapshot_id) m
            from public.signals s where s.created_at >= cutoff order by s.score desc limit 50) t;
        if cycle % 2 = 0 then  -- dashboard every 60 s
            perform json_agg(t) from (select s.id, s.ticker, s.score, s.confidence, s.created_at,
                (select jsonb_build_object('id', n.id, 'title', n.title, 'published_at', n.published_at)
                 from public.news_events n where n.id = s.news_event_id) e,
                (select jsonb_build_object('price', m.price, 'captured_at', m.captured_at)
                 from public.market_snapshots m where m.id = s.market_snapshot_id) m
                from public.signals s order by s.created_at desc, s.id limit 20) t;
            perform json_agg(t) from (select id, provider, ticker, title, url, published_at, summary, event_type
                from public.news_events order by published_at desc, id limit 20) t;
            perform id from public.signals limit 1;
        end if;
    end loop;
end $$;
