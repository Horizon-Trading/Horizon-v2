-- First receipt survives replays and revisions; unknown times stay unknown.
begin;
do $$
declare
    first constant timestamptz := '2026-12-01T15:00:04Z';
    event uuid; before xid; n int;
begin
    insert into public.news_articles (provider, provider_article_id, title, url, published_at, received_at, provider_updated_at)
    values ('test', 'time-1', 'T', 'u', '2026-12-01T15:00:00Z', first, '2026-12-01T15:00:00Z');
    insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at, received_at)
    values ('test', 'time-1', 'AAA', 'T', 'u', '2026-12-01T15:00:00Z', first) returning id, xmin into event, before;

    -- An identical replay received an hour later writes nothing.
    insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at, received_at)
    values ('test', 'time-1', 'AAA', 'T', 'u', '2026-12-01T15:00:00Z', first + interval '1 hour')
    on conflict (provider, provider_event_id, ticker) do update
    set title = excluded.title, received_at = excluded.received_at;
    get diagnostics n = row_count;
    if n <> 0 then raise exception 'identical replay was rewritten'; end if;

    -- A real revision changes the text and keeps the first receipt.
    update public.news_events set title = 'Revised', received_at = first + interval '2 hours' where id = event;
    update public.news_articles set title = 'Revised', received_at = first + interval '2 hours',
           provider_updated_at = '2026-12-01T17:00:00Z' where provider_article_id = 'time-1';
    if (select (title, received_at) from public.news_events where id = event) is distinct from ('Revised'::text, first)
       or (select (title, received_at) from public.news_articles where provider_article_id = 'time-1')
          is distinct from ('Revised'::text, first) then
        raise exception 'first receipt was not preserved';
    end if;

    insert into public.market_snapshots (news_event_id, ticker, price) values (event, 'AAA', 1);
    if (select available_at from public.market_snapshots where news_event_id = event) is null then
        raise exception 'new snapshots must record when they became available';
    end if;
end $$;
rollback;
