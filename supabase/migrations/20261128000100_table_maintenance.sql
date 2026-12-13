-- Per-table maintenance settings (docs/database-performance.md, section 51).
-- Autovacuum stays enabled; no global memory settings are changed.

-- Small rows rewritten in place: worker heartbeats and the trade totals
-- row. Free space on the page lets updates stay HOT (no index writes).
alter table public.worker_status set (fillfactor = 70);
alter table public.portfolio_trade_totals set (fillfactor = 50);

-- Large, growing tables whose recent rows are updated once or twice
-- (pending flags, feature attempts). With the default 20% scale factor a
-- 1M-row table waits for 200k dead tuples; vacuum earlier so the
-- partial recovery indexes and visibility map stay compact.
alter table public.news_events set (autovacuum_vacuum_scale_factor = 0.02,
                                    autovacuum_analyze_scale_factor = 0.02);
alter table public.market_snapshots set (autovacuum_vacuum_scale_factor = 0.02,
                                         autovacuum_analyze_scale_factor = 0.02);
-- Mostly appended: vacuum after inserts so index-only scans stay effective.
alter table public.signals set (autovacuum_vacuum_insert_scale_factor = 0.05);
