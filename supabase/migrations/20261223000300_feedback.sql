-- Private feedback from accounts. Separate from usage consent: sending feedback
-- agrees to nothing else, and may_contact is asked each time.
create table public.feedback (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null references auth.users(id) on delete cascade,
    did_next text not null check (char_length(did_next) between 1 and 2000),
    would_miss text check (char_length(would_miss) between 1 and 2000),
    may_contact boolean not null default false,
    created_at timestamptz not null default now()
);
create index feedback_owner_idx on public.feedback(owner_id, created_at desc);

create function public.limit_feedback() returns trigger
language plpgsql set search_path = public as $$
begin
    perform pg_advisory_xact_lock(hashtextextended('feedback:' || new.owner_id, 0));
    if (select count(*) from public.feedback where owner_id = new.owner_id) >= 50 then
        raise exception 'An account can keep 50 answers' using errcode = 'P0001';
    end if;
    return new;
end $$;
revoke execute on function public.limit_feedback() from public, anon, authenticated;
create trigger feedback_limit before insert on public.feedback for each row execute function public.limit_feedback();

alter table public.feedback enable row level security;
revoke all on public.feedback from anon, authenticated;
grant select, insert, delete on public.feedback to service_role;
