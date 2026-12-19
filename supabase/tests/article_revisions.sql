-- A revision replaces text everywhere once, stays traceable, and cannot be undone
-- by a late replay.
begin;
do $$
declare
    t0 constant timestamptz := '2026-12-01T15:00:00Z';
    article uuid; event uuid; version int; n int;
begin
    -- original, original again, revision, late original, revision again
    foreach version in array array[1, 1, 2, 1, 2] loop
        insert into public.news_articles (provider, provider_article_id, title, url, published_at, provider_updated_at)
        values ('test', 'rev', 'Version ' || version, 'u', t0, t0 + version * interval '1 minute')
        on conflict (provider, provider_article_id) do update
        set title = excluded.title, provider_updated_at = excluded.provider_updated_at;
        select id into article from public.news_articles where provider = 'test' and provider_article_id = 'rev';
        insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at, provider_updated_at, article_id)
        select 'test', 'rev', ticker, 'Version ' || version, 'u', t0, t0 + version * interval '1 minute', article
        from unnest(array['AAA', 'BBB']) as ticker
        on conflict (provider, provider_event_id, ticker) do update
        set title = excluded.title, provider_updated_at = excluded.provider_updated_at;
    end loop;

    if (select array_agg(ticker || ' ' || title order by ticker) from public.news_events where provider_event_id = 'rev')
       is distinct from array['AAA Version 2', 'BBB Version 2']
       or (select title from public.news_articles where id = article) <> 'Version 2' then
        raise exception 'a late replay changed the revised text';
    end if;
    if (select array_agg(data->>'title') from public.news_article_revisions where article_id = article)
       is distinct from array['Version 1'] then
        raise exception 'expected exactly the replaced version to be kept';
    end if;

    -- The same revision in a different payload shape is not a new revision.
    update public.news_articles set raw_data = '{"T": "n"}' where id = article;
    if (select count(*) from public.news_article_revisions where article_id = article) <> 1 then
        raise exception 'a duplicate delivery was recorded as a revision';
    end if;

    -- Worker bookkeeping still updates a revised event.
    select id into event from public.news_events where provider_event_id = 'rev' and ticker = 'AAA';
    update public.news_events set snapshot_attempts = 1 where id = event;
    get diagnostics n = row_count;
    if n <> 1 then raise exception 'retry bookkeeping was blocked'; end if;
end $$;
rollback;
