-- Plan regression checks for feeds, reconciliation and trades. Rolls back.
begin;
insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at, awaiting_snapshot, awaiting_signal)
select 'alpaca', 'qp-' || g, 'T', 'T', 'https://example.invalid', now() - make_interval(secs => g), false, false
from generate_series(1, 20000) g;
analyze public.news_events;
set local enable_seqscan = off;  -- small fixtures: check index usability, not cost choice

create function pg_temp.plan(query text) returns text language plpgsql as $$
declare line text; result text := '';
begin
    for line in execute 'explain (costs off) ' || query loop result := result || line || E'\n'; end loop;
    return result;
end $$;

do $$
declare p text;
begin
    p := pg_temp.plan($q$select id from public.news_events order by published_at desc, id limit 20 offset 0$q$);
    if p not like '%news_events_feed_idx%' or p like '%Sort%' then raise exception 'news feed plan: %', p; end if;
    p := pg_temp.plan($q$select id from public.signals order by created_at desc, id limit 20$q$);
    if p not like '%signals_feed_idx%' or p like '%Sort%' then raise exception 'signal feed plan: %', p; end if;
    p := pg_temp.plan($q$select id from public.orders where not exposure_closed order by created_at, id limit 500$q$);
    if p not like '%orders_open_exposure_idx%' then raise exception 'open exposure plan: %', p; end if;
    p := pg_temp.plan($q$select id from public.orders where id in ('00000000-0000-0000-0000-000000000001')
                          or entry_order_id in ('00000000-0000-0000-0000-000000000001')$q$);
    if p not like '%orders_entry_order_idx%' then raise exception 'entry/exit lookup plan: %', p; end if;
    p := pg_temp.plan($q$select entry_order_id from public.positions where closed_at is not null
                          order by closed_at desc, entry_order_id limit 50$q$);
    if p not like '%positions_closed_idx%' or p like '%Sort%' then raise exception 'closed trades plan: %', p; end if;
end $$;
rollback;
