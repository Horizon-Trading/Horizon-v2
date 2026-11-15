-- Explicit processing state per ticker event, derived from the indexed work
-- flags rather than discovered by scanning snapshots and signals:
--   pending_snapshot -> pending_signal -> complete
--   pending_snapshot -> snapshot_failed (retry budget exhausted)
-- Exposed to PostgREST as a computed field: select=*,processing_state
create function public.processing_state(event public.news_events) returns text
language sql immutable set search_path = public as $$
    select case
        when event.awaiting_snapshot and event.snapshot_attempts >= 5 then 'snapshot_failed'
        when event.awaiting_snapshot then 'pending_snapshot'
        when event.awaiting_signal then 'pending_signal'
        else 'complete'
    end;
$$;
grant execute on function public.processing_state(public.news_events) to service_role;
