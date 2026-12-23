-- Feedback goes away with its account, has a limit, and is closed to browser roles.
begin;
insert into auth.users(id, email) values ('00000000-0000-4000-8000-0000000000a6', 'fa@example.com');
set local role service_role;
do $$
declare ana uuid := '00000000-0000-4000-8000-0000000000a6'; wrong text;
begin
    foreach wrong in array array['', repeat('x', 2001)] loop
        begin
            insert into public.feedback(owner_id, did_next) values (ana, wrong);
            raise exception 'invalid text was accepted' using errcode = 'assert_failure';
        exception when check_violation then null; end;
    end loop;
    insert into public.feedback(owner_id, did_next) select ana, 'n' from generate_series(1, 50);
    if exists (select 1 from public.feedback where may_contact) then raise exception 'contact must be opt-in'; end if;
    begin
        insert into public.feedback(owner_id, did_next) values (ana, 'n');
        raise exception 'no limit' using errcode = 'assert_failure';
    exception when raise_exception then null; end;
    if exists (select 1 from public.usage_consent) then raise exception 'feedback changed the usage choice'; end if;
end $$;
reset role;
delete from auth.users where email = 'fa@example.com';
do $$ begin
    if exists (select 1 from public.feedback) then raise exception 'feedback outlived its account'; end if;
    if has_table_privilege('anon', 'public.feedback', 'select') or has_table_privilege('authenticated', 'public.feedback', 'select') then raise exception 'browser roles can read feedback'; end if;
end $$;
rollback;
