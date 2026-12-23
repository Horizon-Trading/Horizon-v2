-- One row per address, the same answer for a known one, and an hourly limit.
begin;
set local role service_role;
do $$
declare wrong text;
begin
    perform public.request_beta('  Ana@Example.com ', 'updates', '  I read news before the open. ');
    perform public.request_beta('ana@example.com', 'invite_only', 'Someone else typing this address');
    if (select array_agg(email || '/' || contact_preference || '/' || workflow) from public.beta_requests) <> array['ana@example.com/updates/I read news before the open.'] then
        raise exception 'the repeat was stored or changed the first request';
    end if;
    foreach wrong in array array['x', 'a@b', 'a b@example.com', '@example.com', repeat('a', 250) || '@example.com'] loop
        begin
            perform public.request_beta(wrong, 'updates');
            raise exception '% was accepted', wrong using errcode = 'assert_failure';
        exception when check_violation then null; end;
    end loop;
    insert into public.beta_requests(email, contact_preference) select 'p' || i || '@example.com', 'updates' from generate_series(1, 99) i;
    -- A known and an unknown address are refused alike.
    foreach wrong in array array['ana@example.com', 'new@example.com'] loop
        begin
            perform public.request_beta(wrong, 'updates');
            raise exception 'no hourly limit' using errcode = 'assert_failure';
        exception when raise_exception then null; end;
    end loop;
end $$;
reset role;
do $$ begin
    if has_table_privilege('anon', 'public.beta_requests', 'select') or has_table_privilege('authenticated', 'public.beta_requests', 'select')
       or has_function_privilege('anon', 'public.request_beta(text, text, text)', 'execute') then raise exception 'browser roles can use beta requests'; end if;
end $$;
rollback;
