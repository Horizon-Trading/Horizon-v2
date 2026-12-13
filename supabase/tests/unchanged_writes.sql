-- Identical replays and rescoring must not create row versions or history.
begin;
insert into public.news_events (id, provider, provider_event_id, ticker, title, url, published_at)
values ('00000000-0000-0000-0000-0000000000f1', 'test', 'uw-1', 'UWA', 'T', 'https://example.invalid', now());
insert into public.market_snapshots (id, news_event_id, ticker, price)
values ('00000000-0000-0000-0000-0000000000f3', '00000000-0000-0000-0000-0000000000f1', 'UWA', 10);
insert into public.signals (id, news_event_id, market_snapshot_id, ticker, score)
values ('00000000-0000-0000-0000-0000000000f2', '00000000-0000-0000-0000-0000000000f1',
        '00000000-0000-0000-0000-0000000000f3', 'UWA', 50);

do $$
declare before_xmin xid; n int; history int;
begin
    select xmin into before_xmin from public.news_events where id = '00000000-0000-0000-0000-0000000000f1';
    insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at)
    select provider, provider_event_id, ticker, title, url, published_at from public.news_events
    where id = '00000000-0000-0000-0000-0000000000f1'
    on conflict (provider, provider_event_id, ticker) do update
    set title = excluded.title, url = excluded.url, published_at = excluded.published_at;
    get diagnostics n = row_count;
    if n <> 0 then raise exception 'identical event replay was rewritten'; end if;

    update public.news_events set title = 'Changed' where id = '00000000-0000-0000-0000-0000000000f1';
    get diagnostics n = row_count;
    if n <> 1 then raise exception 'changed event was not written'; end if;

    select count(*) into history from public.signal_history where signal_id = '00000000-0000-0000-0000-0000000000f2';
    update public.signals set updated_at = now() + interval '1 minute' where id = '00000000-0000-0000-0000-0000000000f2';
    get diagnostics n = row_count;
    if n <> 0 then raise exception 'timestamp-only rescoring was written'; end if;
    update public.signals set score = 60, updated_at = now() where id = '00000000-0000-0000-0000-0000000000f2';
    get diagnostics n = row_count;
    if n <> 1 then raise exception 'changed score was not written'; end if;
    if (select count(*) from public.signal_history where signal_id = '00000000-0000-0000-0000-0000000000f2') <> history + 1 then
        raise exception 'history should gain exactly one revision';
    end if;
end $$;
rollback;
