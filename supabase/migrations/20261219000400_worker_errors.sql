-- Error counts and the latest ingestion time for feed status.

-- recent_errors counts new problems since errors_since. The window restarts with
-- the first problem more than a day after it began. A problem that continues
-- across heartbeats counts once.
alter table public.worker_status add column recent_errors integer not null default 0;
alter table public.worker_status add column errors_since timestamptz;

create function public.count_worker_errors() returns trigger
language plpgsql set search_path = public as $$
begin
    if tg_op = 'UPDATE' then
        new.recent_errors := old.recent_errors;
        new.errors_since := old.errors_since;
        if (new.status, new.error) is not distinct from (old.status, old.error) then
            return new;
        end if;
    end if;
    if new.status in ('error', 'reconnecting') then
        if new.errors_since is null or new.errors_since < new.updated_at - interval '1 day' then
            new.recent_errors := 0;
            new.errors_since := new.updated_at;
        end if;
        new.recent_errors := new.recent_errors + 1;
    end if;
    return new;
end $$;
revoke execute on function public.count_worker_errors() from public, anon, authenticated;
create trigger worker_status_count_errors before insert or update on public.worker_status
for each row execute function public.count_worker_errors();

create index news_articles_live_received_idx on public.news_articles(received_at desc) where provider = 'alpaca';
