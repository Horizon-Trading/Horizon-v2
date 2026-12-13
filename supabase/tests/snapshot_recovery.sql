-- Run with psql -v ON_ERROR_STOP=1. All test data rolls back.
begin;
do $$
declare
    event_id uuid;
    snapshot_id uuid;
begin
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at)
    values ('alpaca', 'horizon-transaction-test', 'TEST', 'Test', 'https://example.invalid', now())
    returning id into event_id;
    if exists (select 1 from public.pending_snapshot_events(100) where id = event_id) then
        raise exception 'new event must get a grace period before recovery';
    end if;
    update public.news_events set next_snapshot_attempt_at = now() - interval '1 second' where id = event_id;
    if not exists (select 1 from public.pending_snapshot_events(100) where id = event_id) then
        raise exception 'missing event not recoverable';
    end if;
    insert into public.market_snapshots(news_event_id, ticker, price)
    values (event_id, 'TEST', 10) returning id into snapshot_id;
    insert into public.market_snapshots(news_event_id, ticker, price)
    values (event_id, 'TEST', 20) on conflict (news_event_id) do nothing;
    if (select count(*) from public.market_snapshots where news_event_id = event_id) <> 1
       or (select price from public.market_snapshots where id = snapshot_id) <> 10 then
        raise exception 'original snapshot not preserved';
    end if;
    if exists (select 1 from public.pending_snapshot_events(100) where id = event_id) then
        raise exception 'completed event still pending';
    end if;
    delete from public.market_snapshots where id = snapshot_id;
    update public.news_events set snapshot_attempts = 5 where id = event_id;
    if exists (select 1 from public.pending_snapshot_events(100) where id = event_id) then
        raise exception 'exhausted event still pending';
    end if;
end $$;
rollback;

-- Pending flags follow the event through snapshot and signal creation.
begin;
do $$
declare event_id uuid; snapshot_id uuid;
begin
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at, next_snapshot_attempt_at)
    values ('alpaca', 'flag-test', 'TEST', 'Test', 'https://example.invalid', now(), now() - interval '1 minute')
    returning id into event_id;
    if exists (select 1 from public.pending_signal_events(100) where id = event_id) then
        raise exception 'event without snapshot must not be pending a signal';
    end if;
    insert into public.market_snapshots(news_event_id, ticker, price) values (event_id, 'TEST', 10)
    returning id into snapshot_id;
    if (select awaiting_snapshot from public.news_events where id = event_id) then
        raise exception 'snapshot insert must clear awaiting_snapshot';
    end if;
    if not exists (select 1 from public.pending_signal_events(100) where id = event_id) then
        raise exception 'event with snapshot must be pending a signal';
    end if;
    insert into public.signals(news_event_id, market_snapshot_id, ticker, score) values (event_id, snapshot_id, 'TEST', 30);
    if (select awaiting_signal from public.news_events where id = event_id)
       or exists (select 1 from public.pending_signal_events(100) where id = event_id) then
        raise exception 'signal insert must complete the event';
    end if;
end $$;
rollback;

begin;
do $$
declare e public.news_events;
begin
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at)
    values ('alpaca', 'state-test', 'TEST', 'Test', 'https://example.invalid', now()) returning * into e;
    if public.processing_state(e) <> 'pending_snapshot' then raise exception 'new event should await a snapshot'; end if;
    e.snapshot_attempts := 5;
    if public.processing_state(e) <> 'snapshot_failed' then raise exception 'exhausted event should be failed'; end if;
    e.awaiting_snapshot := false;
    if public.processing_state(e) <> 'pending_signal' then raise exception 'captured event should await a signal'; end if;
    e.signal_attempts := 5;
    if public.processing_state(e) <> 'signal_failed' then raise exception 'exhausted signal should be failed'; end if;
    e.awaiting_signal := false;
    if public.processing_state(e) <> 'complete' then raise exception 'signalled event should be complete'; end if;
end $$;
rollback;

begin;
do $$
declare event_id uuid;
begin
    insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at)
    values ('alpaca', 'budget-test', 'TEST', 'Test', 'https://example.invalid', now()) returning id into event_id;
    insert into public.market_snapshots(news_event_id, ticker, price) values (event_id, 'TEST', 10);
    update public.news_events set signal_attempts = 5 where id = event_id;
    if exists (select 1 from public.pending_signal_events(100) where id = event_id) then
        raise exception 'exhausted signal work must leave the queue';
    end if;
    update public.news_events set signal_attempts = 1, next_signal_attempt_at = now() + interval '1 hour' where id = event_id;
    if exists (select 1 from public.pending_signal_events(100) where id = event_id) then
        raise exception 'signal retry must wait for its next attempt time';
    end if;
end $$;
rollback;
