-- Signed-in browsers. Supabase Auth checks the password; this table says who a
-- request belongs to and lets signing out take effect at once. Only a hash of
-- the token is stored. A null user_id is the shared dashboard login, which has
-- no account data.
create table public.user_sessions (
    token_hash text primary key,
    user_id uuid references auth.users(id) on delete cascade,
    email text,
    created_at timestamptz not null default now(),
    expires_at timestamptz not null,
    check ((user_id is null) = (email is null))
);
create index user_sessions_user_idx on public.user_sessions(user_id);
create index user_sessions_expiry_idx on public.user_sessions(expires_at);
alter table public.user_sessions enable row level security;
revoke all on public.user_sessions from anon, authenticated;
grant select, insert, delete on public.user_sessions to service_role;
