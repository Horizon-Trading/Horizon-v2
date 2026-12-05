-- Interrupted work at every pipeline stage stays discoverable by recovery,
-- and only exhausted work leaves the queues. Rolls back.
begin;
do $$
declare
    crashed_before_snapshot uuid;
    crashed_before_signal uuid;
    retrying uuid;
    exhausted uuid;
    features_missing uuid;
    features_attempted uuid;
    snap uuid;
begin
    -- Process died after inserting the event, before the first capture.
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at, next_snapshot_attempt_at)
    values ('alpaca', 'crash-1', 'AAA', 'T', 'https://example.invalid', now(), now() - interval '2 minutes')
    returning id into crashed_before_snapshot;

    -- Process died after the snapshot insert, before the signal upsert.
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at)
    values ('alpaca', 'crash-2', 'BBB', 'T', 'https://example.invalid', now()) returning id into crashed_before_signal;
    insert into public.market_snapshots(news_event_id, ticker, price) values (crashed_before_signal, 'BBB', 5);

    -- Failed four times: still has budget once due.
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at, snapshot_attempts, next_snapshot_attempt_at)
    values ('alpaca', 'retry-4', 'CCC', 'T', 'https://example.invalid', now(), 4, now() - interval '1 second')
    returning id into retrying;

    -- Failed five times: permanently failed, out of the queue but retained.
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at, snapshot_attempts, next_snapshot_attempt_at)
    values ('alpaca', 'retry-5', 'DDD', 'T', 'https://example.invalid', now(), 5, now() - interval '1 second')
    returning id into exhausted;

    if (select count(*) from public.pending_snapshot_events(100) where id in (crashed_before_snapshot, retrying)) <> 2 then
        raise exception 'interrupted and retryable snapshot work must be recoverable';
    end if;
    if exists (select 1 from public.pending_snapshot_events(100) where id = exhausted) then
        raise exception 'exhausted snapshot work must leave the queue';
    end if;
    if public.processing_state((select n from public.news_events n where id = exhausted)) <> 'snapshot_failed' then
        raise exception 'exhausted work must report snapshot_failed';
    end if;
    if not exists (select 1 from public.pending_signal_events(100) where id = crashed_before_signal) then
        raise exception 'snapshot without signal must be recoverable';
    end if;

    -- Snapshot captured while historical features were unavailable.
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at)
    values ('alpaca', 'features-1', 'EEE', 'T', 'https://example.invalid', now()) returning id into features_missing;
    insert into public.market_snapshots(news_event_id, ticker, price, awaiting_features, next_feature_attempt_at)
    values (features_missing, 'EEE', 5, true, now() - interval '1 second');
    -- Feature attempt persisted, then the process died mid-calculation.
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at)
    values ('alpaca', 'features-2', 'FFF', 'T', 'https://example.invalid', now()) returning id into features_attempted;
    insert into public.market_snapshots(news_event_id, ticker, price, awaiting_features, feature_attempts, next_feature_attempt_at)
    values (features_attempted, 'FFF', 5, true, 2, now() - interval '1 second') returning id into snap;

    if (select count(*) from public.market_snapshots
        where awaiting_features and feature_attempts < 3 and next_feature_attempt_at <= now()
          and news_event_id in (features_missing, features_attempted)) <> 2 then
        raise exception 'pending feature work must be recoverable';
    end if;
    update public.market_snapshots set feature_attempts = 3 where id = snap;
    if exists (select 1 from public.market_snapshots where id = snap and awaiting_features and feature_attempts < 3) then
        raise exception 'exhausted feature work must leave the queue';
    end if;
end $$;
-- Runbook transition (docs/incident-recovery.md): resetting an exhausted
-- event's budget returns it to the snapshot queue; capture completes it.
do $$
declare event uuid;
begin
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at,
                                   snapshot_attempts, next_snapshot_attempt_at)
    values ('alpaca', 'reset-1', 'GGG', 'T', 'https://example.invalid', now(), 5, now()) returning id into event;
    if (select public.processing_state(n) from public.news_events n where id = event) <> 'snapshot_failed' then
        raise exception 'exhausted event should be snapshot_failed';
    end if;
    update public.news_events set snapshot_attempts = 0, next_snapshot_attempt_at = now() where id = event;
    if not exists (select 1 from public.pending_snapshot_events(100) p where p.id = event) then
        raise exception 'reset event must be discoverable again';
    end if;
    insert into public.market_snapshots(news_event_id, ticker, price) values (event, 'GGG', 5);
    if (select public.processing_state(n) from public.news_events n where id = event) <> 'pending_signal' then
        raise exception 'captured event should move to pending_signal';
    end if;
end $$;
rollback;
