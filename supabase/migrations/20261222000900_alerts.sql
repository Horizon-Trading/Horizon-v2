-- One row per account, signal and channel. A signal that matches a watchlist but
-- breaks another rule is kept as "suppressed" with the first reason.
create table public.alerts (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null references auth.users(id) on delete cascade,
    signal_id uuid not null references public.signals(id) on delete cascade,
    channel text not null default 'email' check (channel in ('email')),
    status text not null check (status in ('queued', 'suppressed', 'sending', 'sent', 'failed', 'cancelled')),
    reason text,
    attempts integer not null default 0 check (attempts >= 0),
    next_attempt_at timestamptz not null default now(),
    created_at timestamptz not null default now(),
    finished_at timestamptz,
    unique (owner_id, signal_id, channel)
);
create index alerts_due_idx on public.alerts(next_attempt_at) where status in ('queued', 'sending');
create index alerts_signal_idx on public.alerts(signal_id);

-- Runs once per new signal. Retries and rescoring update the existing signal, so
-- they do not get here; the unique key covers everything else.
create function public.queue_alerts() returns trigger
language plpgsql set search_path = public as $$
begin
    insert into public.alerts(owner_id, signal_id, status, reason, finished_at)
    select p.owner_id, new.id, case when why.reason is null then 'queued' else 'suppressed' end, why.reason,
           case when why.reason is not null then now() end
    from public.watchlist_tickers t
    join public.alert_preferences p on p.watchlist_id = t.watchlist_id and p.enabled
    join public.news_events e on e.id = new.news_event_id
    cross join lateral (select case
        when e.provider <> 'alpaca' or e.source = 'test' then 'not_live'
        when e.recovered then 'recovered'
        when e.published_at < now() - interval '15 minutes' then 'stale'
        when p.paused then 'paused'
        when public.in_quiet_hours(now(), p.quiet_start, p.quiet_end, p.time_zone) then 'quiet_hours'
        when p.direction is not null and p.direction is distinct from new.analysis->>'direction' then 'direction'
        when new.score is null or new.score < p.min_score then 'below_threshold' end as reason) why
    where t.ticker = new.ticker
    on conflict (owner_id, signal_id, channel) do nothing;
    return null;
exception when others then
    -- An alert must never stop a signal from being saved.
    raise warning 'Alerts for signal % were not queued: %', new.id, sqlerrm;
    return null;
end $$;
revoke execute on function public.queue_alerts() from public, anon, authenticated;
create trigger signals_queue_alerts after insert on public.signals
for each row execute function public.queue_alerts();

alter table public.alerts enable row level security;
revoke all on public.alerts from anon, authenticated;
grant select, insert, update on public.alerts to service_role;
