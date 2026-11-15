-- pending_signal_events() probed every historical event against snapshots
-- and signals each cycle. Track signal work explicitly, like snapshots.
alter table public.news_events add column awaiting_signal boolean not null default false;
alter table public.news_events alter column awaiting_signal set default true;

-- Existing events that are still waiting: no signal yet. Events still
-- awaiting a snapshot are included; they become eligible once it exists.
update public.news_events n set awaiting_signal = true
where not exists (select 1 from public.signals s where s.news_event_id = n.id)
  and (n.awaiting_snapshot
       or exists (select 1 from public.market_snapshots m where m.news_event_id = n.id));

create function public.mark_signal_created() returns trigger
language plpgsql set search_path = public as $$
begin
    update public.news_events set awaiting_signal = false
    where id = new.news_event_id and awaiting_signal;
    return null;
end $$;
create trigger signals_mark_created after insert on public.signals
for each row execute function public.mark_signal_created();

create index news_events_awaiting_signal_idx on public.news_events(received_at, id)
    where awaiting_signal and not awaiting_snapshot;

create or replace function public.pending_signal_events(batch_size integer default 20)
returns setof public.news_events language sql stable security invoker set search_path = public as $$
    select n.* from public.news_events n
    where n.awaiting_signal
      and not n.awaiting_snapshot
      and n.provider = 'alpaca'
      and exists (select 1 from public.market_snapshots m where m.news_event_id = n.id)
      and not exists (select 1 from public.signals s where s.news_event_id = n.id)
    order by n.received_at, n.id limit greatest(1, least(batch_size, 100));
$$;
