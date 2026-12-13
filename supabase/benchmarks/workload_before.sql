-- One hour at the branch-base cadence (commit 9d69efb):
-- recovery and trading every 30 s, heartbeats written every cycle,
-- a portfolio snapshot with embedded history every 60 s, one visible
-- dashboard tab polling every 30 s.
do $$
declare cutoff timestamptz := (select max(created_at) - interval '15 minutes' from public.signals);
begin
    for cycle in 1..120 loop  -- every 30 s
        perform json_agg(t) from (select * from public.pending_snapshot_events(20)) t;
        perform json_agg(t) from (select * from public.pending_signal_events(20)) t;
        perform json_agg(t) from (select m.*, (select to_jsonb(n) from public.news_events n where n.id = m.news_event_id) e
            from public.market_snapshots m where m.feature_attempts < 3 and m.next_feature_attempt_at <= now()
            order by m.next_feature_attempt_at limit 20) t;
        insert into public.worker_status(component, status, updated_at) values ('recovery', 'ok', now())
            on conflict (component) do update set status = excluded.status, updated_at = excluded.updated_at;
        -- trading cycle
        perform json_agg(t) from (select * from public.orders where not exposure_closed order by created_at limit 500) t;
        perform json_agg(t) from (select * from public.positions where quantity > 0) t;
        perform json_agg(t) from (select * from public.orders where purpose = 'entry' and not exposure_closed) t;
        perform json_agg(t) from (select s.*, (select to_jsonb(n) from public.news_events n where n.id = s.news_event_id) e,
            (select to_jsonb(m) from public.market_snapshots m where m.id = s.market_snapshot_id) m
            from public.signals s where s.created_at >= cutoff order by s.score desc limit 50) t;
        insert into public.worker_status(component, status, updated_at) values ('paper_trader', 'ok', now())
            on conflict (component) do update set status = excluded.status, updated_at = excluded.updated_at;
        -- dashboard tab
        perform json_agg(t) from (select s.*, (select to_jsonb(n) from public.news_events n where n.id = s.news_event_id) e,
            (select to_jsonb(m) from public.market_snapshots m where m.id = s.market_snapshot_id) m
            from public.signals s order by s.created_at desc, s.id limit 20) t;
        perform json_agg(t) from (select * from public.news_events order by published_at desc, id limit 20) t;
        if cycle % 2 = 0 then  -- every 60 s: portfolio snapshot carrying a month of history
            insert into public.portfolio_snapshots(equity, cash, buying_power, trading_enabled, broker_positions, history)
            select equity, cash, buying_power, trading_enabled, broker_positions, history
            from public.portfolio_snapshots order by captured_at desc limit 1;
        end if;
    end loop;
end $$;
