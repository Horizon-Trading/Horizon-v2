-- news_events_snapshot_retry_idx (where snapshot_attempts < 5) matched almost
-- every historical event and is superseded by news_events_awaiting_snapshot_idx,
-- which holds only events still waiting for a snapshot. Dropping it removes
-- index maintenance from every event write.
drop index if exists public.news_events_snapshot_retry_idx;
