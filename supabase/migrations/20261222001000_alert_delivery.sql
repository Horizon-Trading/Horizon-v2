-- Hands due alerts to the worker. Each is leased for ten minutes; if the worker
-- stops before reporting back, it becomes due again. Opt-in, pause and quiet hours
-- are checked again here, just before delivery.
create function public.claim_alerts(batch_size integer default 20)
returns table (alert_id uuid, signal_id uuid, attempt integer, recipient text, watchlist text, unsubscribe_token uuid)
language plpgsql security definer set search_path = '' as $$
#variable_conflict use_column
begin
    return query
    with due as (
        select a.id, a.owner_id, a.attempts, a.created_at from public.alerts a
        where a.status in ('queued', 'sending') and a.next_attempt_at <= now()
        order by a.next_attempt_at limit least(greatest(batch_size, 1), 100) for update skip locked
    ), checked as (
        select d.id, u.email::text as email, w.name, p.unsubscribe_token,
            case when not coalesce(p.enabled, false) or p.paused then 'opted_out'
                 when public.in_quiet_hours(now(), p.quiet_start, p.quiet_end, p.time_zone) then 'quiet_hours'
                 when d.created_at < now() - interval '1 hour' then 'expired'
                 when d.attempts >= 4 then 'too_many_attempts'
                 when coalesce(u.email, '') = '' then 'no_address' end as problem
        from due d
        left join public.alert_preferences p on p.owner_id = d.owner_id
        left join public.watchlists w on w.id = p.watchlist_id
        left join auth.users u on u.id = d.owner_id
    ), changed as (
        update public.alerts a set
            status = case when c.problem is null then 'sending' when c.problem in ('too_many_attempts', 'no_address') then 'failed' else 'cancelled' end,
            reason = c.problem,
            attempts = a.attempts + (c.problem is null)::integer,
            next_attempt_at = case when c.problem is null then now() + interval '10 minutes' else a.next_attempt_at end,
            finished_at = case when c.problem is not null then now() end
        from checked c where a.id = c.id
        returning a.id, a.signal_id, a.attempts, a.status
    )
    select c.id, c.signal_id, c.attempts, k.email, k.name, k.unsubscribe_token
    from changed c join checked k on k.id = c.id where c.status = 'sending';
end $$;

-- Records one attempt. A failed one is tried again after 1, 5 and 25 minutes. A
-- late report about an earlier attempt changes nothing.
create function public.finish_alert(alert_id uuid, attempt integer, error text default null) returns void
language sql set search_path = public as $$
    update public.alerts set
        status = case when error is null then 'sent' when attempts >= 4 then 'failed' else 'queued' end,
        reason = left(error, 100),
        next_attempt_at = case when error is null or attempts >= 4 then next_attempt_at else now() + interval '1 minute' * power(5, attempts - 1) end,
        finished_at = case when error is null or attempts >= 4 then now() end
    where id = alert_id and attempts = attempt and status = 'sending';
$$;
revoke execute on function public.claim_alerts(integer), public.finish_alert(uuid, integer, text) from public, anon, authenticated;
grant execute on function public.claim_alerts(integer), public.finish_alert(uuid, integer, text) to service_role;

-- Turning alerts off, pausing them or unsubscribing cancels what is still waiting.
create function public.cancel_queued_alerts() returns trigger
language plpgsql set search_path = public as $$
begin
    update public.alerts set status = 'cancelled', reason = 'opted_out', finished_at = now()
    where owner_id = new.owner_id and status = 'queued';
    return null;
end $$;
revoke execute on function public.cancel_queued_alerts() from public, anon, authenticated;
create index alerts_queued_owner_idx on public.alerts(owner_id) where status = 'queued';
create trigger alert_preferences_cancel after update on public.alert_preferences
for each row when (old.enabled and not old.paused and (new.paused or not new.enabled))
execute function public.cancel_queued_alerts();
