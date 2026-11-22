-- History stores superseded revisions only. Rolls back.
begin;
insert into public.news_events (id, provider, provider_event_id, ticker, title, url, published_at)
values ('00000000-0000-0000-0000-0000000000d1', 'test', 'sh-1', 'SHA', 'T', 'https://example.invalid', now());
insert into public.market_snapshots (id, news_event_id, ticker, price)
values ('00000000-0000-0000-0000-0000000000d3', '00000000-0000-0000-0000-0000000000d1', 'SHA', 10);
insert into public.signals (id, news_event_id, market_snapshot_id, ticker, score)
values ('00000000-0000-0000-0000-0000000000d2', '00000000-0000-0000-0000-0000000000d1',
        '00000000-0000-0000-0000-0000000000d3', 'SHA', 50);
do $$
declare sid uuid := '00000000-0000-0000-0000-0000000000d2';
begin
    if exists (select 1 from public.signal_history where signal_id = sid) then
        raise exception 'insert should not copy the signal into history';
    end if;
    update public.signals set score = 60, updated_at = now() + interval '1 minute' where id = sid;
    if (select count(*) from public.signal_history where signal_id = sid) <> 1
       or (select (data->>'score')::numeric from public.signal_history where signal_id = sid) <> 50 then
        raise exception 'update should record the superseded revision';
    end if;
    -- A legacy row already holding the current revision is not duplicated.
    insert into public.signal_history(signal_id, data) select id, to_jsonb(s) from public.signals s where id = sid;
    update public.signals set score = 70, updated_at = now() + interval '2 minutes' where id = sid;
    if (select count(*) from public.signal_history where signal_id = sid) <> 2 then
        raise exception 'legacy current-revision copy should not be duplicated';
    end if;
end $$;
rollback;
