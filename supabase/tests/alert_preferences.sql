-- Quiet hours across midnight and clock changes, and rules the database keeps itself.
begin;
insert into auth.users(id, email) values
    ('00000000-0000-4000-8000-0000000000a2', 'pa@example.com'), ('00000000-0000-4000-8000-0000000000b2', 'pb@example.com');
set local role service_role;
do $$
declare
    ana uuid := '00000000-0000-4000-8000-0000000000a2'; ben uuid := '00000000-0000-4000-8000-0000000000b2'; list uuid; wrong text;
begin
    -- 22:00 to 07:00 in New York, winter (UTC-5) and summer (UTC-4).
    if array(select public.in_quiet_hours(at::timestamptz, '22:00', '07:00', 'America/New_York') from unnest(array[
        '2030-01-10 02:59Z', '2030-01-10 03:00Z', '2030-01-10 05:00Z', '2030-01-10 11:59Z', '2030-01-10 12:00Z', '2030-07-10 02:00Z', '2030-07-10 11:00Z']) at)
       <> array[false, true, true, true, false, true, false] then raise exception 'overnight quiet hours are wrong'; end if;
    if not public.in_quiet_hours('2030-01-10 12:30Z', '12:00', '13:00', 'UTC') or public.in_quiet_hours('2030-01-10 13:00Z', '12:00', '13:00', 'UTC')
       or public.in_quiet_hours(now(), null, null, 'UTC') then raise exception 'daytime quiet hours are wrong'; end if;

    insert into public.watchlists(owner_id, name) values (ana, 'Mine') returning id into list;
    insert into public.alert_preferences(owner_id) values (ana);
    if (select enabled from public.alert_preferences where owner_id = ana) then raise exception 'alerts must start off'; end if;
    update public.alert_preferences set enabled = true, watchlist_id = list where owner_id = ana;
    foreach wrong in array array['min_score = 101', 'min_score = -1', 'direction = ''short''', 'quiet_start = ''22:00''',
                                 'quiet_start = ''22:00'', quiet_end = ''22:00''', 'time_zone = ''Mars/Base'''] loop
        begin
            execute 'update public.alert_preferences set ' || wrong;
            raise exception '% was accepted', wrong using errcode = 'assert_failure';
        exception when check_violation or invalid_parameter_value then null; end;
    end loop;
    begin
        insert into public.alert_preferences(owner_id, enabled, watchlist_id) values (ben, true, list);
        raise exception 'used the list of another account' using errcode = 'assert_failure';
    exception when foreign_key_violation then null; end;
    delete from public.watchlists where id = list;
    if (select enabled or watchlist_id is not null from public.alert_preferences where owner_id = ana) then
        raise exception 'alerts stayed on without a list';
    end if;
end $$;
rollback;
