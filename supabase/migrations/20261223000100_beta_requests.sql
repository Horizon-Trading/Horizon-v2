-- People who asked to join the beta. Private: only the server can read it.
create table public.beta_requests (
    id uuid primary key default gen_random_uuid(),
    email text not null unique check (email = lower(btrim(email)) and char_length(email) <= 254 and email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
    workflow text check (char_length(workflow) between 1 and 500),
    contact_preference text not null check (contact_preference in ('invite_only', 'updates')),
    created_at timestamptz not null default now()
);
create index beta_requests_created_idx on public.beta_requests(created_at);

-- Stores a request once. The caller cannot tell whether the address was known: the
-- hourly limit is checked first, and a repeat changes nothing and returns nothing.
create function public.request_beta(email text, contact_preference text, workflow text default null) returns void
language plpgsql set search_path = public as $$
begin
    perform pg_advisory_xact_lock(hashtextextended('beta_requests', 0));
    if (select count(*) from public.beta_requests where created_at > now() - interval '1 hour') >= 100 then
        raise exception 'Too many requests' using errcode = 'P0001';
    end if;
    insert into public.beta_requests(email, contact_preference, workflow)
    values (lower(btrim(request_beta.email)), request_beta.contact_preference, nullif(btrim(request_beta.workflow), ''))
    on conflict on constraint beta_requests_email_key do nothing;
end $$;
revoke execute on function public.request_beta(text, text, text) from public, anon, authenticated;
grant execute on function public.request_beta(text, text, text) to service_role;

alter table public.beta_requests enable row level security;
revoke all on public.beta_requests from anon, authenticated;
grant select, insert, delete on public.beta_requests to service_role;
