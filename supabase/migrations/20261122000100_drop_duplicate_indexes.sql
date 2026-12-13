-- Exact duplicates of indexes created by later unique constraints
-- (market_snapshots_news_event_unique, signals_news_event_unique). Each
-- duplicate doubles index maintenance on every snapshot and signal write and
-- competes for cache; the unique indexes serve every lookup they served.
drop index if exists public.market_snapshots_news_event_id_idx;
drop index if exists public.signals_news_event_id_idx;
