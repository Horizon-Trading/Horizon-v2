-- Query shapes issued by the code at the branch base (commit 9d69efb),
-- translated from PostgREST requests. Run on a database migrated up to
-- 20261107000100 with representative_data.sql and portfolio_data.sql.
\ir measure.sql
-- PostgREST sends filter values as literals; so does the benchmark.
select max(created_at) - interval '15 minutes' as cutoff from public.signals \gset
select * from pg_temp.measure('recovery: pending snapshots (every 30 s)',
    $q$select * from public.pending_snapshot_events(20)$q$)
union all select * from pg_temp.measure('recovery: pending signals (every 30 s)',
    $q$select * from public.pending_signal_events(20)$q$)
union all select * from pg_temp.measure('recovery: features (every 30 s)',
    $q$select m.*, (select to_jsonb(n) from public.news_events n where n.id = m.news_event_id) as news_event
       from public.market_snapshots m
       where m.feature_attempts < 3 and m.next_feature_attempt_at <= now()
       order by m.next_feature_attempt_at limit 20$q$)
union all select * from pg_temp.measure('api: GET /news (page 1)',
    $q$select * from public.news_events order by published_at desc, id limit 20$q$)
union all select * from pg_temp.measure('api: GET /signals (page 1)',
    $q$select s.*, (select to_jsonb(n) from public.news_events n where n.id = s.news_event_id) as news_event,
              (select to_jsonb(m) from public.market_snapshots m where m.id = s.market_snapshot_id) as market_snapshot
       from public.signals s order by s.created_at desc, s.id limit 20$q$)
union all select * from pg_temp.measure('api: GET /portfolio (snapshot)',
    $q$select * from public.portfolio_snapshots order by captured_at desc limit 1$q$)
union all select * from pg_temp.measure('api: GET /portfolio (trade stats)',
    $q$select public.portfolio_trade_stats()$q$)
union all select * from pg_temp.measure('trader: entry candidates (every 30 s)',
    format($q$select s.*, (select to_jsonb(n) from public.news_events n where n.id = s.news_event_id) as news_event,
              (select to_jsonb(m) from public.market_snapshots m where m.id = s.market_snapshot_id) as market_snapshot
       from public.signals s where s.created_at >= %L
       order by s.score desc limit 50$q$, :'cutoff'));
