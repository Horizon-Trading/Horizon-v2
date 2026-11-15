-- Bounded, idempotent backfill of shared articles for historical events.
-- Each call links up to batch_size provider articles. Event IDs, timestamps,
-- snapshots and signals are untouched; only news_events.article_id is set.
-- Call repeatedly (core.backfill_articles) until it returns 0.
create index news_events_unlinked_idx on public.news_events(provider, provider_event_id)
    where article_id is null;

create function public.backfill_news_articles(batch_size integer default 200)
returns integer language plpgsql security invoker set search_path = public as $$
declare
    providers text[];
    article_ids text[];
    linked integer;
begin
    select array_agg(provider), array_agg(provider_event_id) into providers, article_ids
    from (
        select provider, provider_event_id from public.news_events
        where article_id is null
        group by provider, provider_event_id
        order by provider, provider_event_id
        limit greatest(1, least(batch_size, 2000))
    ) pending;
    if providers is null then
        return 0;
    end if;

    insert into public.news_articles
        (provider, provider_article_id, title, url, summary, event_type, source, author,
         symbols, published_at, raw_data, received_at)
    select distinct on (e.provider, e.provider_event_id)
           e.provider, e.provider_event_id, e.title, e.url, e.summary, e.event_type, e.source, e.author,
           array(select x.ticker from public.news_events x
                 where x.provider = e.provider and x.provider_event_id = e.provider_event_id
                 order by x.ticker),
           e.published_at, e.raw_data,
           min(e.received_at) over (partition by e.provider, e.provider_event_id)
    from public.news_events e
    join unnest(providers, article_ids) as p(provider, provider_event_id)
      on e.provider = p.provider and e.provider_event_id = p.provider_event_id
    -- Prefer an event that still carries the provider payload.
    order by e.provider, e.provider_event_id, (e.raw_data is null), e.received_at, e.id
    on conflict (provider, provider_article_id) do nothing;

    update public.news_events e set article_id = a.id
    from unnest(providers, article_ids) as p(provider, provider_event_id)
    join public.news_articles a
      on a.provider = p.provider and a.provider_article_id = p.provider_event_id
    where e.article_id is null
      and e.provider = p.provider and e.provider_event_id = p.provider_event_id;
    get diagnostics linked = row_count;
    return linked;
end $$;
revoke execute on function public.backfill_news_articles(integer) from public, anon, authenticated;
grant execute on function public.backfill_news_articles(integer) to service_role;
