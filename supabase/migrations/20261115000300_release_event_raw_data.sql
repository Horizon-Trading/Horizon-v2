-- Clears the per-ticker copy of the provider payload once the shared article
-- holds an identical payload. Bounded and idempotent: run repeatedly after
-- backfill_news_articles has linked events, until it returns 0. Events whose
-- article has no payload, or a different one, keep their own copy.
-- Only legacy rows still carry a payload; this index shrinks as they are
-- released, so batches never rescan already-released history.
create index news_events_legacy_raw_idx on public.news_events(id) where raw_data is not null;

create function public.release_event_raw_data(batch_size integer default 500)
returns integer language plpgsql security invoker set search_path = public as $$
declare released integer;
begin
    with batch as (
        select e.id from public.news_events e
        join public.news_articles a on a.id = e.article_id
        where e.raw_data is not null and a.raw_data = e.raw_data
        order by e.id
        limit greatest(1, least(batch_size, 5000))
        for update of e skip locked
    )
    update public.news_events e set raw_data = null
    from batch where e.id = batch.id;
    get diagnostics released = row_count;
    return released;
end $$;
revoke execute on function public.release_event_raw_data(integer) from public, anon, authenticated;
grant execute on function public.release_event_raw_data(integer) to service_role;
