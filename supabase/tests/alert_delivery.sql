-- Claims, retries, and stopping delivery when the person opts out.
begin;
insert into auth.users(id, email) values ('00000000-0000-4000-8000-000000000041', 'del1@example.com'), ('00000000-0000-4000-8000-000000000042', 'del2@example.com');
set local role service_role;
create function pg_temp.alert(ticker text) returns void language plpgsql as $$
declare news uuid; begin
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at)
    values ('alpaca', gen_random_uuid()::text, ticker, 't', 'https://example.com', now()) returning id into news;
    insert into public.signals(news_event_id, ticker, score) values (news, ticker, 90);
end $$;
do $$
declare
    one uuid := '00000000-0000-4000-8000-000000000041'; two uuid := '00000000-0000-4000-8000-000000000042'; person uuid; got record; waits numeric[] := '{}';
begin
    foreach person in array array[one, two] loop
        insert into public.watchlists(id, owner_id, name) values (person, person, 'L');
        insert into public.watchlist_tickers(watchlist_id, owner_id, ticker) values (person, person, 'DLV');
        insert into public.alert_preferences(owner_id, enabled, watchlist_id) values (person, true, person);
    end loop;
    perform pg_temp.alert('DLV');

    -- Both are claimed once. The second person unsubscribes before delivery fails.
    if array(select recipient from public.claim_alerts() order by 1) <> array['del1@example.com', 'del2@example.com'] then raise exception 'wrong recipients'; end if;
    if exists (select 1 from public.claim_alerts()) then raise exception 'an alert was handed out twice'; end if;
    update public.alert_preferences set enabled = false where owner_id = two;
    perform public.finish_alert(id, 1, 'Timeout') from public.alerts;
    update public.alerts set next_attempt_at = now();
    select * into got from public.claim_alerts();
    if got.recipient <> 'del1@example.com' or got.attempt <> 2 then raise exception 'retry is wrong: %', got; end if;
    if (select status || reason from public.alerts where owner_id = two) <> 'cancelledopted_out' then raise exception 'sent after opting out'; end if;

    -- An old report is ignored; the wait grows and the fourth failure is the last.
    perform public.finish_alert(got.alert_id, 1);
    if (select status from public.alerts where owner_id = one) <> 'sending' then raise exception 'a late report was accepted'; end if;
    for i in 2..4 loop
        perform public.finish_alert(got.alert_id, i, 'Timeout');
        waits := waits || (select extract(epoch from next_attempt_at - now()) / 60 from public.alerts where id = got.alert_id);
        update public.alerts set next_attempt_at = now() where id = got.alert_id;
        perform public.claim_alerts();
    end loop;
    if waits[1:2] <> array[5, 25]::numeric[] or (select status || attempts from public.alerts where id = got.alert_id) <> 'failed4' then
        raise exception 'retries are not bounded: % %', waits, (select status || attempts from public.alerts where id = got.alert_id);
    end if;

    -- A worker that never reports back also runs out of attempts.
    update public.alerts set status = 'sending', finished_at = null where id = got.alert_id;
    perform public.claim_alerts();
    if (select reason from public.alerts where id = got.alert_id) <> 'too_many_attempts' then raise exception 'a lost alert is retried forever'; end if;

    -- Unsubscribing cancels what is waiting, and only that.
    perform pg_temp.alert('DLV');
    if (select count(*) from public.alerts where status = 'queued') <> 1 then raise exception 'expected one waiting alert'; end if;
    update public.alert_preferences set enabled = false where unsubscribe_token = (select unsubscribe_token from public.alert_preferences where owner_id = one);
    if exists (select 1 from public.alerts where status = 'queued') or exists (select 1 from public.claim_alerts()) then raise exception 'unsubscribing did not cancel'; end if;
    if (select count(*) from public.alerts where status = 'failed') <> 1 then raise exception 'history was changed'; end if;

    -- Quiet hours that start meanwhile, and alerts that waited too long.
    update public.alert_preferences set enabled = true where owner_id = one;
    perform pg_temp.alert('DLV');
    update public.alert_preferences set time_zone = 'UTC', quiet_start = (now() at time zone 'UTC')::time - interval '1 hour', quiet_end = (now() at time zone 'UTC')::time + interval '1 hour' where owner_id = one;
    perform public.claim_alerts();
    update public.alert_preferences set quiet_start = null, quiet_end = null where owner_id = one;
    perform pg_temp.alert('DLV');
    update public.alerts set created_at = now() - interval '61 minutes' where status = 'queued';
    perform public.claim_alerts();
    if array(select distinct reason from public.alerts where owner_id = one and status = 'cancelled' order by 1) <> array['expired', 'opted_out', 'quiet_hours'] then
        raise exception 'recheck before delivery is wrong';
    end if;
end $$;
reset role;
do $$ begin
    if has_function_privilege('authenticated', 'public.claim_alerts(integer)', 'execute') or has_function_privilege('anon', 'public.finish_alert(uuid, integer, text)', 'execute') then
        raise exception 'browser roles can deliver alerts';
    end if;
end $$;
rollback;
