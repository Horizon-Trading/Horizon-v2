-- Local benchmark data only. Never run against production.
-- Generates processed Alpaca history shaped like the live pipeline:
-- multi-ticker articles, one snapshot and one signal per event, and a small
-- pending tail. Adjust :articles for scale (default 30000 articles).
\if :{?articles}
\else
\set articles 30000
\endif

begin;
create temporary table bench_articles on commit drop as
select a as n,
       'bench-' || a as provider_event_id,
       timestamptz '2026-06-01' + make_interval(mins => a * 5) as published_at,
       1 + (a % 3) as ticker_count,
       jsonb_build_object(
           'T', 'n', 'id', a, 'headline', 'Benchmark headline ' || a,
           'summary', repeat('Summary text for benchmark article. ', 8),
           'content', repeat('<p>Benchmark article content paragraph.</p>', 40),
           'author', 'Bench', 'source', 'benzinga', 'url', 'https://example.com/bench/' || a,
           'symbols', jsonb_build_array('T' || (a % 400), 'U' || (a % 300), 'V' || (a % 200)),
           'created_at', timestamptz '2026-06-01' + make_interval(mins => a * 5),
           'updated_at', timestamptz '2026-06-01' + make_interval(mins => a * 5)
       ) as raw
from generate_series(1, :articles) a;

insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at,
    received_at, source, author, event_type, summary, raw_data, snapshot_attempts, next_snapshot_attempt_at)
select 'alpaca', a.provider_event_id, t.ticker, 'Benchmark headline ' || a.n,
       'https://example.com/bench/' || a.n, a.published_at, a.published_at + interval '2 seconds',
       'benzinga', 'Bench', 'other', 'Summary text for benchmark article.', a.raw,
       1, a.published_at + interval '30 seconds'
from bench_articles a
cross join lateral (
    select value as ticker from jsonb_array_elements_text(a.raw -> 'symbols') with ordinality s(value, i)
    where i <= a.ticker_count
) t;

-- Every event except the newest 20 has a snapshot; feature work is complete.
insert into public.market_snapshots (news_event_id, ticker, price, volume, captured_at,
    price_observed_at, feature_attempts, next_feature_attempt_at, feature_data,
    price_change, market_adjusted_return, volatility, relative_volume)
select n.id, n.ticker, 100, 100000, n.received_at, n.received_at, 3, n.received_at,
       jsonb_build_object('status', 'complete', 'window', 20,
           'bars', (select jsonb_agg(jsonb_build_object('date', d, 'close', 100 + d, 'volume', 1000)) from generate_series(1, 21) d),
           'benchmark_bars', (select jsonb_agg(jsonb_build_object('date', d, 'close', 400 + d, 'volume', 1000)) from generate_series(1, 21) d),
           'daily_log_returns', (select jsonb_agg(0.001 * d) from generate_series(1, 20) d)),
       0.01, 0.002, 0.3, 1.1
from public.news_events n
where n.provider = 'alpaca'
  and n.id not in (select id from public.news_events where provider = 'alpaca' order by received_at desc limit 20);

-- Every snapshot except the newest 10 has a signal.
insert into public.signals (news_event_id, market_snapshot_id, ticker, score, confidence,
    expected_return, probability_profit, model_version, analysis, created_at)
select m.news_event_id, m.id, m.ticker, 50, 0.33, 0.001, 0.52, 'normal-log-returns-v1',
       jsonb_build_object('event_type', 'other', 'direction', 'watch',
           'model', jsonb_build_object('paths', 10000, 'histogram_counts', (select jsonb_agg(d) from generate_series(1, 20) d))),
       m.captured_at
from public.market_snapshots m
where m.id not in (select id from public.market_snapshots order by captured_at desc limit 10);
commit;

vacuum analyze public.news_events, public.market_snapshots, public.signals, public.signal_history;
