-- Size of each recovery queue, for /status and incident diagnostics. Each
-- count is served by the queue's partial index, so it reads only pending
-- rows, never history.
create function public.recovery_backlog() returns jsonb
language sql stable security invoker set search_path = public as $$
    select jsonb_build_object(
        'snapshots', (select count(*) from public.news_events
                      where awaiting_snapshot and snapshot_attempts < 5),
        'snapshots_due', (select count(*) from public.news_events
                          where awaiting_snapshot and snapshot_attempts < 5 and next_snapshot_attempt_at <= now()),
        'signals', (select count(*) from public.news_events
                    where awaiting_signal and not awaiting_snapshot and signal_attempts < 5),
        'features', (select count(*) from public.market_snapshots
                     where awaiting_features and feature_attempts < 3),
        'oldest_pending_snapshot', (select min(next_snapshot_attempt_at) from public.news_events
                                    where awaiting_snapshot and snapshot_attempts < 5));
$$;
revoke execute on function public.recovery_backlog() from public, anon, authenticated;
grant execute on function public.recovery_backlog() to service_role;
