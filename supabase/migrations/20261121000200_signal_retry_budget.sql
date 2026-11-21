-- A signal that fails permanently (for example inconsistent inputs) was
-- returned by pending_signal_events() and retried every cycle forever.
-- Give signal work the same bounded retry budget as snapshots.
-- Constant defaults keep both column additions metadata-only.
alter table public.news_events
    add column signal_attempts integer not null default 0 check (signal_attempts >= 0),
    add column next_signal_attempt_at timestamptz not null default '-infinity';

drop index if exists public.news_events_awaiting_signal_idx;
create index news_events_awaiting_signal_idx on public.news_events(next_signal_attempt_at, id)
    where awaiting_signal and not awaiting_snapshot and signal_attempts < 5;

create or replace function public.pending_signal_events(batch_size integer default 20)
returns setof public.news_events language sql stable security invoker set search_path = public as $$
    select n.* from public.news_events n
    where n.awaiting_signal
      and not n.awaiting_snapshot
      and n.signal_attempts < 5
      and n.next_signal_attempt_at <= now()
      and n.provider = 'alpaca'
      and exists (select 1 from public.market_snapshots m where m.news_event_id = n.id)
      and not exists (select 1 from public.signals s where s.news_event_id = n.id)
    order by n.next_signal_attempt_at, n.id limit greatest(1, least(batch_size, 100));
$$;

create or replace function public.processing_state(event public.news_events) returns text
language sql immutable set search_path = public as $$
    select case
        when event.awaiting_snapshot and event.snapshot_attempts >= 5 then 'snapshot_failed'
        when event.awaiting_snapshot then 'pending_snapshot'
        when event.awaiting_signal and event.signal_attempts >= 5 then 'signal_failed'
        when event.awaiting_signal then 'pending_signal'
        else 'complete'
    end;
$$;
