-- pending_snapshot_events() scanned every historical event because processed
-- events keep snapshot_attempts = 1 and therefore stayed inside the old
-- partial-index predicate. Track snapshot work explicitly instead.
--
-- Added with default false (metadata-only, no table rewrite), so existing
-- rows start as "done"; new rows default to pending from here on.
alter table public.news_events add column awaiting_snapshot boolean not null default false;
alter table public.news_events alter column awaiting_snapshot set default true;

-- Mark the genuinely pending historical tail (one scan, few rows updated).
update public.news_events n set awaiting_snapshot = true
where n.snapshot_attempts < 5
  and not exists (select 1 from public.market_snapshots m where m.news_event_id = n.id);

create function public.mark_snapshot_captured() returns trigger
language plpgsql set search_path = public as $$
begin
    update public.news_events set awaiting_snapshot = false
    where id = new.news_event_id and awaiting_snapshot;
    return null;
end $$;
create trigger market_snapshots_mark_captured after insert on public.market_snapshots
for each row execute function public.mark_snapshot_captured();

create index news_events_awaiting_snapshot_idx on public.news_events(next_snapshot_attempt_at, id)
    where awaiting_snapshot and snapshot_attempts < 5;

create or replace function public.pending_snapshot_events(batch_size integer default 20)
returns setof public.news_events
language sql stable security invoker set search_path = public
as $$
    select n.* from public.news_events n
    where n.awaiting_snapshot
      and n.snapshot_attempts < 5
      and n.next_snapshot_attempt_at <= now()
      and n.provider = 'alpaca'
      -- Defensive: the trigger keeps the flag exact, this guards manual edits.
      and not exists (select 1 from public.market_snapshots m where m.news_event_id = n.id)
    order by n.next_snapshot_attempt_at, n.id
    limit greatest(1, least(batch_size, 100));
$$;
