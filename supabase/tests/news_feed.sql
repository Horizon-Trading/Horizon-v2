-- An article appears once with all of its tickers, and pages do not repeat rows.
begin;
insert into public.news_articles (provider, provider_article_id, title, url, symbols, published_at)
select 'test', 'nf-' || g, 'Article ' || g, 'u', '{}', '2030-03-02T00:00:00Z'::timestamptz + (g % 2) * interval '1 hour' from generate_series(1, 9) g;
insert into public.news_events (provider, provider_event_id, article_id, ticker, title, url, published_at)
select 'test', a.provider_article_id, a.id, t, a.title, 'u', a.published_at
from public.news_articles a, unnest(case a.provider_article_id when 'nf-1' then array['NFB', 'NFA'] when 'nf-2' then array['NFC'] else '{}'::text[] end) t
where a.provider = 'test';
insert into public.signals (news_event_id, ticker) select id, ticker from public.news_events where ticker = 'NFA';

do $$
declare found jsonb; seen uuid[] := '{}'; page jsonb[]; last jsonb;
begin
    select row into found from public.news_feed(100) row where row->>'title' = 'Article 1';
    if (select count(*) from public.news_feed(100) row where row->>'title' = 'Article 1') <> 1
       or jsonb_path_query_array(found, '$.tickers[*].ticker') <> '["NFA", "NFB"]'
       or found->'tickers'->0->>'signal_id' is null or found->'tickers'->1->'signal_id' <> 'null' then
        raise exception 'two-ticker article: %', found;
    end if;
    if (select row->'tickers' from public.news_feed(100) row where row->>'title' = 'Article 3') <> '[]' then
        raise exception 'an unrelated article must have no tickers';
    end if;
    loop
        select array_agg(row) into page from public.news_feed(2, (last->>'published_at')::timestamptz, (last->>'id')::uuid) row
        where row->>'provider' = 'test';
        exit when page is null;
        seen := seen || array(select (row->>'id')::uuid from unnest(page) with ordinality t(row, position) order by position);
        last := page[array_length(page, 1)];
    end loop;
    if seen is distinct from array(select id from public.news_articles where provider = 'test' order by published_at desc, id) then
        raise exception 'paging lost or repeated articles: %', seen;
    end if;
end $$;
set local role service_role;
select count(*) from public.news_feed(5);
rollback;
