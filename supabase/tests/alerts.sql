-- One alert per person and signal, and a reason for every match that is not sent.
begin;
insert into auth.users(id, email) select ('00000000-0000-4000-8000-0000000003' || lpad(i::text, 2, '0'))::uuid, 'al' || i || '@example.com' from generate_series(1, 6) i;
set local role service_role;
do $$
declare
    clock time := (now() at time zone 'UTC')::time; ids uuid[]; n integer; news uuid; made uuid; got text; item record;
begin
    ids := array(select ('00000000-0000-4000-8000-0000000003' || lpad(i::text, 2, '0'))::uuid from generate_series(1, 6) i);
    -- 1 matches, 2 is paused, 3 is in quiet hours, 4 wants long only, 5 wants a higher score, 6 never opted in.
    for n in 1..6 loop
        insert into public.watchlists(id, owner_id, name) values (ids[n], ids[n], 'L');
        insert into public.watchlist_tickers(watchlist_id, owner_id, ticker) values (ids[n], ids[n], 'ALRT');
        insert into public.alert_preferences(owner_id, enabled, watchlist_id, min_score, time_zone, paused, direction, quiet_start, quiet_end)
        values (ids[n], n <> 6, ids[n], case n when 5 then 80 else 50 end, 'UTC', n = 2, case n when 4 then 'long' end,
                case n when 3 then clock - interval '1 hour' end, case n when 3 then clock + interval '1 hour' end);
    end loop;

    for item in select * from (values
        ('live', 'alpaca', null, false, interval '1 minute', 'ALRT', 'queued,paused,quiet_hours,direction,below_threshold'),
        ('recovered', 'alpaca', null, true, interval '1 minute', 'ALRT', 'recovered,recovered,recovered,recovered,recovered'),
        ('stale', 'alpaca', null, false, interval '16 minutes', 'ALRT', 'stale,stale,stale,stale,stale'),
        ('test', 'alpaca', 'test', false, interval '1 minute', 'ALRT', 'not_live,not_live,not_live,not_live,not_live'),
        ('other', 'alpaca', null, false, interval '1 minute', 'OTHR', '')) v(key, provider, source, recovered, age, ticker, expected)
    loop
        insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at, source, recovered)
        values (item.provider, 'alert-' || item.key, item.ticker, 't', 'https://example.com', now() - item.age, item.source, item.recovered) returning id into news;
        -- The worker saves with an upsert and may do it again after a failure.
        for i in 1..3 loop
            insert into public.signals(news_event_id, ticker, score, analysis) values (news, item.ticker, 60 + i, '{"direction": "watch"}')
            on conflict (news_event_id) do update set score = excluded.score returning id into made;
        end loop;
        select coalesce(string_agg(coalesce(reason, status), ',' order by owner_id), '') into got from public.alerts where signal_id = made;
        if got <> item.expected then raise exception '%: expected "%", got "%"', item.key, item.expected, got; end if;
    end loop;
    if (select count(*) from public.alerts where status = 'queued') <> 1 then raise exception 'exactly one alert must be queued'; end if;

    -- A signal without a score never alerts.
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at) values ('alpaca', 'alert-null', 'ALRT', 't', 'https://example.com', now()) returning id into news;
    insert into public.signals(news_event_id, ticker) values (news, 'ALRT') returning id into made;
    if (select reason from public.alerts where signal_id = made and owner_id = ids[1]) <> 'below_threshold' then raise exception 'a signal without a score must not alert'; end if;
end $$;
reset role;
do $$ begin
    if has_table_privilege('authenticated', 'public.alerts', 'select') or has_table_privilege('anon', 'public.alert_preferences', 'select') then raise exception 'browser roles can read alerts'; end if;
end $$;
-- When queueing itself fails, the signal is still saved.
alter table public.alerts add constraint broken check (channel <> 'email') not valid;
set local client_min_messages = error;
do $$ declare news uuid; begin
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at) values ('alpaca', 'alert-broken', 'ALRT', 't', 'https://example.com', now()) returning id into news;
    insert into public.signals(news_event_id, ticker, score) values (news, 'ALRT', 90);
    if exists (select 1 from public.alerts a join public.signals s on s.id = a.signal_id where s.news_event_id = news) then raise exception 'the test did not break queueing'; end if;
end $$;
rollback;
