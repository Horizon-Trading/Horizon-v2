-- The hot path no longer writes an attempt row before its first snapshot
-- capture. New events instead start with a short grace period so recovery
-- does not race the in-flight first attempt. Metadata-only change.
alter table public.news_events
    alter column next_snapshot_attempt_at set default now() + interval '60 seconds';
