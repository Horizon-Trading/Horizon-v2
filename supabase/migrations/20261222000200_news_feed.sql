-- One row per article, newest first, with every ticker it affects.
create index news_articles_feed_idx on public.news_articles(published_at desc, id);

create function public.news_feed(row_limit integer, after_time timestamptz default null, after_id uuid default null)
returns setof jsonb
language sql stable security invoker set search_path = public as $$
    with page as materialized (
        select a.* from public.news_articles a
        where after_time is null or (a.published_at <= after_time and (a.published_at < after_time or a.id > after_id))
        order by a.published_at desc, a.id limit least(greatest(row_limit, 1), 100))
    select jsonb_build_object('id', p.id, 'provider', p.provider, 'title', p.title, 'url', p.url, 'summary', p.summary,
        'event_type', p.event_type, 'source', p.source, 'author', p.author, 'published_at', p.published_at, 'received_at', p.received_at,
        'recovered', coalesce((select bool_or(e.recovered) from public.news_events e where e.article_id = p.id), false),
        -- Only stored links count; nothing is guessed from the text.
        'tickers', coalesce((select jsonb_agg(jsonb_build_object('ticker', e.ticker, 'signal_id', s.id) order by e.ticker)
                             from public.news_events e left join public.signals s on s.news_event_id = e.id
                             where e.article_id = p.id), '[]'))
    from page p order by p.published_at desc, p.id;
$$;
revoke execute on function public.news_feed(integer, timestamptz, uuid) from public, anon, authenticated;
grant execute on function public.news_feed(integer, timestamptz, uuid) to service_role;
