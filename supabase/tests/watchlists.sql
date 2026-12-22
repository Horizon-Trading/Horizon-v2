-- Lists stay with their owner, symbols are kept once, and deleting the account
-- removes its sessions and lists.
begin;
insert into auth.users(id, email) values
    ('00000000-0000-4000-8000-0000000000a1', 'wa@example.com'), ('00000000-0000-4000-8000-0000000000b1', 'wb@example.com');
set local role service_role;
do $$
declare
    ana uuid := '00000000-0000-4000-8000-0000000000a1'; ben uuid := '00000000-0000-4000-8000-0000000000b1'; list uuid; bad text;
begin
    insert into public.user_sessions(token_hash, user_id, email, expires_at) values ('h', ana, 'wa@example.com', now() + interval '1 day');
    insert into public.watchlists(owner_id, name) values (ana, 'Tech') returning id into list;
    insert into public.watchlists(owner_id, name) values (ben, 'Tech');
    for i in 1..2 loop
        insert into public.watchlist_tickers(watchlist_id, owner_id, ticker) values (list, ana, 'BRK.B') on conflict do nothing;
    end loop;
    if (select count(*) from public.watchlist_tickers where watchlist_id = list) <> 1 then raise exception 'symbol kept twice'; end if;
    begin
        insert into public.watchlist_tickers(watchlist_id, owner_id, ticker) values (list, ben, 'AAA');
        raise exception 'another account changed the list' using errcode = 'assert_failure';
    exception when foreign_key_violation then null; end;
    begin
        insert into public.watchlists(owner_id, name) values (ana, 'tech');
        raise exception 'same name twice' using errcode = 'assert_failure';
    exception when unique_violation then null; end;
    foreach bad in array array['aapl', ' AAPL', 'A B', '', '1A', 'ABCDEFGHIJKLMNOP'] loop
        begin
            insert into public.watchlist_tickers(watchlist_id, owner_id, ticker) values (list, ana, bad);
            raise exception 'symbol % was accepted', bad using errcode = 'assert_failure';
        exception when check_violation then null; end;
    end loop;
    insert into public.watchlist_tickers(watchlist_id, owner_id, ticker) select list, ana, 'T' || g from generate_series(1, 99) g;
    insert into public.watchlist_tickers(watchlist_id, owner_id, ticker) values (list, ana, 'BRK.B') on conflict do nothing;
    begin
        insert into public.watchlist_tickers(watchlist_id, owner_id, ticker) values (list, ana, 'MORE');
        raise exception 'no limit on symbols' using errcode = 'assert_failure';
    exception when raise_exception then null; end;
    insert into public.watchlists(owner_id, name) select ana, 'L' || g from generate_series(1, 19) g;
    begin
        insert into public.watchlists(owner_id, name) values (ana, 'One more');
        raise exception 'no limit on lists' using errcode = 'assert_failure';
    exception when raise_exception then null; end;
end $$;
reset role;
delete from auth.users where email = 'wa@example.com';
do $$ begin
    if exists (select 1 from public.user_sessions where token_hash = 'h') or (select count(*) from public.watchlists) <> 1
       or exists (select 1 from public.watchlist_tickers) then raise exception 'account data was left behind'; end if;
    if has_table_privilege('authenticated', 'public.watchlists', 'select') or has_table_privilege('anon', 'public.user_sessions', 'select') then
        raise exception 'browser roles can read account data';
    end if;
end $$;
rollback;
