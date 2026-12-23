-- What one account wants to be alerted about. No row means alerts are off.
create table public.alert_preferences (
    owner_id uuid primary key references auth.users(id) on delete cascade,
    enabled boolean not null default false,
    paused boolean not null default false,
    watchlist_id uuid,
    min_score double precision not null default 60 check (min_score between 0 and 100),
    direction text check (direction in ('long', 'watch')),
    quiet_start time,
    quiet_end time,
    time_zone text not null default 'America/New_York',
    -- Lets the link in a message turn alerts off without signing in.
    unsubscribe_token uuid not null default gen_random_uuid() unique,
    updated_at timestamptz not null default now(),
    foreign key (watchlist_id, owner_id) references public.watchlists(id, owner_id) on delete set null (watchlist_id),
    check ((quiet_start is null) = (quiet_end is null)),
    check (quiet_start <> quiet_end)
);
create index alert_preferences_watchlist_idx on public.alert_preferences(watchlist_id) where enabled;

create function public.check_alert_preferences() returns trigger
language plpgsql set search_path = public as $$
begin
    if (tg_op = 'INSERT' or new.time_zone is distinct from old.time_zone)
       and not exists (select 1 from pg_timezone_names where name = new.time_zone) then
        raise exception 'Unknown time zone' using errcode = '22023';
    end if;
    -- Alerts need a list to watch. Deleting the list turns them off.
    new.enabled := new.enabled and new.watchlist_id is not null;
    new.updated_at := now();
    return new;
end $$;
revoke execute on function public.check_alert_preferences() from public, anon, authenticated;
create trigger alert_preferences_check before insert or update on public.alert_preferences
for each row execute function public.check_alert_preferences();

-- Whether a moment falls in a daily quiet period, which may run past midnight.
-- The start is quiet, the end is not.
create function public.in_quiet_hours(at timestamptz, quiet_start time, quiet_end time, time_zone text) returns boolean
language sql stable set search_path = public as $$
    select coalesce(case when quiet_start < quiet_end then clock >= quiet_start and clock < quiet_end
                         else clock >= quiet_start or clock < quiet_end end, false)
    from (select (at at time zone time_zone)::time as clock) local
$$;
revoke execute on function public.in_quiet_hours(timestamptz, time, time, text) from public, anon, authenticated;
grant execute on function public.in_quiet_hours(timestamptz, time, time, text) to service_role;

alter table public.alert_preferences enable row level security;
revoke all on public.alert_preferences from anon, authenticated;
grant select, insert, update on public.alert_preferences to service_role;
