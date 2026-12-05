-- Rollback-only checks for shared article storage and historical backfill.
begin;
-- Legacy shape: two ticker rows for one article, each with its own payload copy.
insert into public.news_events (id, provider, provider_event_id, ticker, title, url, published_at, received_at, raw_data)
values
    ('a0000000-0000-0000-0000-000000000001', 'alpaca', 'legacy-1', 'AAA', 'Legacy', 'https://example.com/l1',
     '2026-11-01T14:00:00Z', '2026-11-01T14:00:03Z', '{"id": "legacy-1", "content": "body"}'),
    ('a0000000-0000-0000-0000-000000000002', 'alpaca', 'legacy-1', 'BBB', 'Legacy', 'https://example.com/l1',
     '2026-11-01T14:00:00Z', '2026-11-01T14:00:02Z', '{"id": "legacy-1", "content": "body"}'),
    ('a0000000-0000-0000-0000-000000000003', 'alpaca', 'legacy-2', 'CCC', 'Legacy 2', 'https://example.com/l2',
     '2026-11-01T15:00:00Z', '2026-11-01T15:00:01Z', '{"id": "legacy-2"}');
insert into public.market_snapshots (id, news_event_id, ticker, price, captured_at)
values ('b0000000-0000-0000-0000-000000000001', 'a0000000-0000-0000-0000-000000000001', 'AAA', 10, '2026-11-01T14:00:04Z');
insert into public.signals (id, news_event_id, market_snapshot_id, ticker, score)
values ('c0000000-0000-0000-0000-000000000001', 'a0000000-0000-0000-0000-000000000001',
        'b0000000-0000-0000-0000-000000000001', 'AAA', 30);

do $$
declare linked integer; total integer := 0;
begin
    loop
        linked := public.backfill_news_articles(1);  -- smallest batches
        exit when linked = 0;
        total := total + linked;
    end loop;
    if exists (select 1 from public.news_events where article_id is null) then
        raise exception 'backfill left unlinked events';
    end if;
    if (select count(*) from public.news_articles where provider_article_id in ('legacy-1', 'legacy-2')) <> 2 then
        raise exception 'one article per provider article expected';
    end if;
    if (select symbols from public.news_articles where provider_article_id = 'legacy-1') <> array['AAA', 'BBB'] then
        raise exception 'article symbols must list every ticker event';
    end if;
    if (select received_at from public.news_articles where provider_article_id = 'legacy-1') <> '2026-11-01T14:00:02Z' then
        raise exception 'article receipt time must be the earliest event receipt';
    end if;
    if (select count(distinct article_id) from public.news_events where provider_event_id = 'legacy-1') <> 1 then
        raise exception 'ticker events of one article must share it';
    end if;
    -- Existing identities and relationships are preserved.
    if (select received_at from public.news_events where id = 'a0000000-0000-0000-0000-000000000001') <> '2026-11-01T14:00:03Z'
       or (select market_snapshot_id from public.signals where id = 'c0000000-0000-0000-0000-000000000001')
          <> 'b0000000-0000-0000-0000-000000000001' then
        raise exception 'backfill must not change events, snapshots or signals';
    end if;
    if public.backfill_news_articles(100) <> 0 then
        raise exception 'backfill must be idempotent';
    end if;
end $$;

-- Payload release only clears copies identical to the article payload.
update public.news_events set raw_data = '{"id": "legacy-2", "edited": true}'
    where id = 'a0000000-0000-0000-0000-000000000003';
do $$
begin
    while public.release_event_raw_data(1) > 0 loop end loop;
    if exists (select 1 from public.news_events where provider_event_id = 'legacy-1' and raw_data is not null) then
        raise exception 'identical payload copies should be released';
    end if;
    if (select raw_data from public.news_events where id = 'a0000000-0000-0000-0000-000000000003') is null then
        raise exception 'a differing payload copy must be kept';
    end if;
    if (select raw_data from public.news_articles where provider_article_id = 'legacy-1') is null then
        raise exception 'article payload must remain';
    end if;
end $$;
rollback;

-- Repeated delivery, provider revisions and stale replays.
begin;
insert into public.news_articles (provider, provider_article_id, title, url, published_at, provider_updated_at, symbols)
values ('alpaca', 'rev-1', 'Original', 'https://example.com/r', '2026-11-02T14:00:00Z', '2026-11-02T14:00:00Z', '{AAA}')
on conflict (provider, provider_article_id) do update set title = excluded.title, provider_updated_at = excluded.provider_updated_at;
insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at)
values ('alpaca', 'rev-1', 'AAA', 'Original', 'https://example.com/r', '2026-11-02T14:00:00Z')
on conflict (provider, provider_event_id, ticker) do update set title = excluded.title;

do $$
declare first_update timestamptz; first_xmin xid;
begin
    select updated_at, xmin into first_update, first_xmin from public.news_articles where provider_article_id = 'rev-1';
    -- Identical replay: no duplicate row and no rewrite.
    insert into public.news_articles (provider, provider_article_id, title, url, published_at, provider_updated_at, symbols)
    values ('alpaca', 'rev-1', 'Original', 'https://example.com/r', '2026-11-02T14:00:00Z', '2026-11-02T14:00:00Z', '{AAA}')
    on conflict (provider, provider_article_id) do update set title = excluded.title,
        url = excluded.url, provider_updated_at = excluded.provider_updated_at, symbols = excluded.symbols;
    if (select count(*) from public.news_articles where provider_article_id = 'rev-1') <> 1 then
        raise exception 'replay must not duplicate an article';
    end if;
    if (select xmin from public.news_articles where provider_article_id = 'rev-1') <> first_xmin then
        raise exception 'identical replay must not rewrite the article';
    end if;
    -- Legitimate provider revision is applied.
    insert into public.news_articles (provider, provider_article_id, title, url, published_at, provider_updated_at, symbols)
    values ('alpaca', 'rev-1', 'Revised', 'https://example.com/r', '2026-11-02T14:00:00Z', '2026-11-02T15:00:00Z', '{AAA,BBB}')
    on conflict (provider, provider_article_id) do update set title = excluded.title,
        provider_updated_at = excluded.provider_updated_at, symbols = excluded.symbols;
    if (select title from public.news_articles where provider_article_id = 'rev-1') <> 'Revised' then
        raise exception 'newer revision must be stored';
    end if;
    -- Late replay of the original does not roll it back.
    insert into public.news_articles (provider, provider_article_id, title, url, published_at, provider_updated_at, symbols)
    values ('alpaca', 'rev-1', 'Original', 'https://example.com/r', '2026-11-02T14:00:00Z', '2026-11-02T14:00:00Z', '{AAA}')
    on conflict (provider, provider_article_id) do update set title = excluded.title,
        provider_updated_at = excluded.provider_updated_at, symbols = excluded.symbols;
    if (select title from public.news_articles where provider_article_id = 'rev-1') <> 'Revised' then
        raise exception 'stale replay must not overwrite a newer revision';
    end if;
    -- Ticker events stay unique per article and ticker.
    insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at)
    values ('alpaca', 'rev-1', 'AAA', 'Revised', 'https://example.com/r', '2026-11-02T14:00:00Z')
    on conflict (provider, provider_event_id, ticker) do update set title = excluded.title;
    if (select count(*) from public.news_events where provider_event_id = 'rev-1') <> 1 then
        raise exception 'replayed ticker event must not duplicate';
    end if;
end $$;
-- New-shape writes: one payload per article, ticker events reference it.
do $$
declare article uuid;
begin
    insert into public.news_articles (provider, provider_article_id, title, url, published_at, symbols, raw_data)
    values ('alpaca', 'shared-1', 'H', 'https://example.invalid', now(), array['AAA', 'BBB', 'CCC'],
            jsonb_build_object('content', repeat('x', 4000)))
    returning id into article;
    insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at, article_id)
    select 'alpaca', 'shared-1', t, 'H', 'https://example.invalid', now(), article
    from unnest(array['AAA', 'BBB', 'CCC']) t;
    if (select count(*) from public.news_events where provider_event_id = 'shared-1' and raw_data is null
        and article_id = article) <> 3 then
        raise exception 'new ticker events must reference the article without a payload copy';
    end if;
    if (select count(*) from public.news_articles where provider_article_id = 'shared-1' and raw_data ? 'content') <> 1 then
        raise exception 'the payload must be stored exactly once';
    end if;
end $$;
rollback;
