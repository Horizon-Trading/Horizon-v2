-- Record when each stage happened so delays can be measured (all UTC):
--   news_events.published_at    the provider published the article
--   news_events.received_at     the worker first received it
--   market_snapshots.available_at  the snapshot was stored and usable
--   signals.created_at          the signal was first created
--
-- Existing snapshots keep a null available_at: the time was never recorded.
alter table public.market_snapshots add column available_at timestamptz;
alter table public.market_snapshots alter column available_at set default now();

-- The worker now sends received_at with every delivery. A replay must not move
-- the first receipt. Runs before news_events_skip_unchanged (alphabetical), so
-- an identical replay is still skipped.
create function public.keep_first_receipt() returns trigger
language plpgsql set search_path = public as $$
begin
    new.received_at := old.received_at;
    return new;
end $$;
revoke execute on function public.keep_first_receipt() from public, anon, authenticated;
create trigger news_events_keep_first_receipt before update on public.news_events
for each row execute function public.keep_first_receipt();

create or replace function public.news_articles_apply_revision() returns trigger
language plpgsql set search_path = public as $$
begin
    new.received_at := old.received_at;
    if old.provider_updated_at is not null
       and (new.provider_updated_at is null or new.provider_updated_at < old.provider_updated_at) then
        return null;  -- stale replay: keep the newer stored revision
    end if;
    if (to_jsonb(new) - 'updated_at') is not distinct from (to_jsonb(old) - 'updated_at') then
        return null;  -- identical replay: skip the write entirely
    end if;
    new.updated_at := now();
    return new;
end $$;
