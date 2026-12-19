-- The recovered label follows the first delivery, whichever feed repeats it.
begin;
do $$
declare live boolean; again boolean;
begin
    for live in select unnest(array[true, false]) loop
        foreach again in array array[live, not live] loop
            insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at, recovered)
            values ('test', 'gap-' || live, 'AAA', 'T' || again, 'u', now(), not again)
            on conflict (provider, provider_event_id, ticker) do update
            set title = excluded.title, recovered = excluded.recovered;
        end loop;
        if (select recovered from public.news_events where provider = 'test' and provider_event_id = 'gap-' || live) <> (not live) then
            raise exception 'a repeated delivery changed the recovered label';
        end if;
    end loop;
    begin
        insert into public.feed_gaps (feed, started_at, ended_at) values ('test', now(), now() - interval '1 second');
        raise exception 'a gap cannot end before it starts';
    exception when check_violation then null;
    end;
end $$;
rollback;
