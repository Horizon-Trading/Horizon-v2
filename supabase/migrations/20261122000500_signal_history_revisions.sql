-- signal_history copied every new signal in full (including analysis), so
-- the table duplicated `signals` one-for-one and every signal insert wrote
-- twice. The current revision already lives in `signals`; history now keeps
-- only superseded revisions: the old row, written when a signal changes.
-- Existing history rows are kept.
create or replace function public.record_signal_history() returns trigger
language plpgsql set search_path = public as $$
declare
    previous jsonb := to_jsonb(old);
begin
    if (to_jsonb(new) - 'updated_at') is not distinct from (previous - 'updated_at') then
        return new;
    end if;
    -- Rows written before this migration already hold the old revision.
    if not exists (
        select 1 from (
            select data from public.signal_history where signal_id = old.id
            order by recorded_at desc, id desc limit 1
        ) latest where latest.data = previous
    ) then
        insert into public.signal_history(signal_id, recorded_at, data)
        values (old.id, old.updated_at, previous);
    end if;
    return new;
end $$;

drop trigger signal_history_after_write on public.signals;
create trigger signal_history_after_update after update on public.signals
for each row execute function public.record_signal_history();
