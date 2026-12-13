-- Query shapes issued by the optimized code, translated from PostgREST
-- requests. Run on a fully migrated database with representative_data.sql,
-- portfolio_data.sql, then backfill_news_articles/release_event_raw_data
-- (as production will after deployment).
\ir measure.sql
-- PostgREST sends filter values as literals; so does the benchmark.
select max(created_at) - interval '15 minutes' as cutoff from public.signals \gset
select * from pg_temp.measure('recovery: pending snapshots (300 s idle)',
    $q$select id, provider, ticker, title, event_type, published_at, snapshot_attempts, next_snapshot_attempt_at,
              signal_attempts, awaiting_snapshot, awaiting_signal from public.pending_snapshot_events(20)$q$)
union all select * from pg_temp.measure('recovery: pending signals (300 s idle)',
    $q$select id, provider, ticker, title, event_type, published_at, snapshot_attempts, next_snapshot_attempt_at,
              signal_attempts, awaiting_snapshot, awaiting_signal from public.pending_signal_events(20)$q$)
union all select * from pg_temp.measure('recovery: features (300 s idle)',
    $q$select m.id, m.news_event_id, m.ticker, m.price, m.volume, m.captured_at, m.price_observed_at, m.feature_attempts,
              (select jsonb_build_object('id', n.id, 'provider', n.provider, 'ticker', n.ticker, 'title', n.title,
                                         'event_type', n.event_type, 'published_at', n.published_at)
               from public.news_events n where n.id = m.news_event_id) as news_event
       from public.market_snapshots m
       where m.awaiting_features and m.feature_attempts < 3 and m.next_feature_attempt_at <= now()
       order by m.next_feature_attempt_at, m.id limit 20$q$)
union all select * from pg_temp.measure('api: GET /news (page 1)',
    $q$select id, provider, provider_event_id, article_id, ticker, title, url, published_at, received_at, source,
              author, event_type, summary, created_at, snapshot_attempts, snapshot_error
       from public.news_events order by published_at desc, id limit 20$q$)
union all select * from pg_temp.measure('api: GET /signals (page 1)',
    $q$select s.id, s.news_event_id, s.market_snapshot_id, s.ticker, s.score, s.confidence, s.expected_return,
              s.probability_profit, s.model_version, s.created_at, s.updated_at,
              (select jsonb_build_object('id', n.id, 'provider', n.provider, 'ticker', n.ticker, 'title', n.title,
                                         'published_at', n.published_at) from public.news_events n where n.id = s.news_event_id) as news_event,
              (select jsonb_build_object('id', m.id, 'price', m.price, 'volume', m.volume,
                                         'relative_volume', m.relative_volume, 'captured_at', m.captured_at)
               from public.market_snapshots m where m.id = s.market_snapshot_id) as market_snapshot
       from public.signals s order by s.created_at desc, s.id limit 20$q$)
union all select * from pg_temp.measure('api: GET /portfolio (snapshot)',
    $q$select id, captured_at, equity, cash, buying_power, trading_enabled, broker_positions, history_error
       from public.portfolio_snapshots order by captured_at desc limit 1$q$)
union all select * from pg_temp.measure('api: GET /portfolio (trade stats)',
    $q$select public.portfolio_trade_stats()$q$)
union all select * from pg_temp.measure('trader: entry candidates (every 30 s)',
    format($q$select s.id, s.ticker, s.score, s.probability_profit, s.expected_return, s.model_version, s.created_at,
              s.analysis->>'direction' as direction,
              (select jsonb_build_object('provider', n.provider, 'source', n.source, 'published_at', n.published_at)
               from public.news_events n where n.id = s.news_event_id) as news_event,
              (select jsonb_build_object('price_observed_at', m.price_observed_at)
               from public.market_snapshots m where m.id = s.market_snapshot_id) as market_snapshot
       from public.signals s where s.created_at >= %L
       order by s.score desc limit 50$q$, :'cutoff'));
