-- Plan regression checks: recovery discovery must use the pending-work
-- indexes, never a scan over processed history. Rolls back.
begin;
insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at,
    awaiting_snapshot, awaiting_signal, snapshot_attempts, next_snapshot_attempt_at)
select 'alpaca', 'plan-' || g, 'T' || (g % 50), 'Plan', 'https://example.invalid', now(),
       false, false, 1, now() - interval '1 day'
from generate_series(1, 20000) g;
analyze public.news_events;

do $$
declare plan text; line text;
begin
    plan := '';
    for line in execute $q$explain (costs off) select n.* from public.news_events n
        where n.awaiting_snapshot and n.snapshot_attempts < 5 and n.next_snapshot_attempt_at <= now()
          and n.provider = 'alpaca'
          and not exists (select 1 from public.market_snapshots m where m.news_event_id = n.id)
        order by n.next_snapshot_attempt_at, n.id limit 20$q$ loop
        plan := plan || line || E'\n';
    end loop;
    if plan not like '%news_events_awaiting_snapshot_idx%' or plan like '%Seq Scan on news_events%' then
        raise exception 'pending snapshot discovery does not use its index: %', plan;
    end if;

    plan := '';
    for line in execute $q$explain (costs off) select n.* from public.news_events n
        where n.awaiting_signal and not n.awaiting_snapshot and n.provider = 'alpaca'
          and exists (select 1 from public.market_snapshots m where m.news_event_id = n.id)
          and n.signal_attempts < 5 and n.next_signal_attempt_at <= now()
          and not exists (select 1 from public.signals s where s.news_event_id = n.id)
        order by n.next_signal_attempt_at, n.id limit 20$q$ loop
        plan := plan || line || E'\n';
    end loop;
    if plan not like '%news_events_awaiting_signal_idx%' or plan like '%Seq Scan on news_events%' then
        raise exception 'pending signal discovery does not use its index: %', plan;
    end if;
end $$;
-- Backlog counts read only the pending partial indexes.
do $$
declare plan text := ''; line text; backlog jsonb := public.recovery_backlog();
begin
    for line in execute $q$explain (costs off) select count(*) from public.news_events
        where awaiting_snapshot and snapshot_attempts < 5$q$ loop
        plan := plan || line || E'\n';
    end loop;
    if plan not like '%news_events_awaiting_snapshot_idx%' then
        raise exception 'snapshot backlog count does not use its index: %', plan;
    end if;
    if not backlog ?& array['snapshots', 'snapshots_due', 'signals', 'features', 'oldest_pending_snapshot'] then
        raise exception 'unexpected backlog shape %', backlog;
    end if;
end $$;
rollback;
