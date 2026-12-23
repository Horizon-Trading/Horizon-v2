-- A scripted journey gives each count once, and only with consent.
begin;
insert into auth.users(id, email) values ('00000000-0000-4000-8000-0000000000a5', 'ua@example.com'), ('00000000-0000-4000-8000-0000000000b5', 'ub@example.com');
set local role service_role;
do $$
declare
    ana uuid := '00000000-0000-4000-8000-0000000000a5'; ben uuid := '00000000-0000-4000-8000-0000000000b5'; got text;
    ids uuid[] := array(select gen_random_uuid() from generate_series(1, 5)); today date := (now() at time zone 'America/New_York')::date;
begin
    perform public.record_usage(ids[1], 'visit', ana);  -- not asked yet
    perform public.set_usage_consent(ana, true);
    perform public.set_usage_consent(ben, false);
    for attempt in 1..2 loop  -- every event is sent twice, as after a lost answer
        perform public.record_usage(ids[1], 'sample_opened');
        perform public.record_usage(ids[2], 'visit', ana);
        perform public.record_usage(ids[3], 'signal_inspected', ana);
        perform public.record_usage(ids[4], 'watchlist_created', ana);
        perform public.record_usage(gen_random_uuid(), 'signal_inspected', ben);
    end loop;
    perform public.record_usage(gen_random_uuid(), 'visit', ana);  -- another tab on the same day
    select string_agg(value::text, ',') into got from public.usage_summary(today, today);
    if got <> '1,1,1,1,0,0' then raise exception 'first day: %', got; end if;

    -- The next days: the earlier visit moves into the past.
    for back in 1..2 loop
        perform set_config('role', 'none', true);  -- the server itself cannot change events
        update public.usage_events set day = day - 1 where owner_id = ana;
        perform set_config('role', 'service_role', true);
        perform public.record_usage(gen_random_uuid(), 'visit', ana);
        perform public.record_usage(gen_random_uuid(), 'visit', ana);
    end loop;
    select string_agg(value::text, ',') into got from public.usage_summary(today - 7, today);
    if got <> '1,1,1,1,1,1' then raise exception 'after three days: %', got; end if;

    begin
        perform public.record_usage(gen_random_uuid(), 'sample_opened', ana);
        raise exception 'demo traffic was tied to an account' using errcode = 'assert_failure';
    exception when check_violation then null; end;

    perform public.set_usage_consent(ana, false);
    perform public.record_usage(gen_random_uuid(), 'visit', ana);
    if exists (select 1 from public.usage_events where owner_id is not null) then raise exception 'events were kept or added after opting out'; end if;
end $$;
reset role;
do $$ begin
    if has_table_privilege('anon', 'public.usage_events', 'select') or has_table_privilege('authenticated', 'public.usage_consent', 'select') then raise exception 'browser roles can read usage'; end if;
    if (select array_agg(column_name::text order by column_name) from information_schema.columns where table_schema = 'public' and table_name = 'usage_events')
       <> array['created_at', 'day', 'event_id', 'kind', 'owner_id'] then raise exception 'usage events must not hold anything else'; end if;
end $$;
rollback;
