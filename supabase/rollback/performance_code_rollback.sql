-- Makes the schema compatible with the pre-optimization code (commit
-- 9d69efb) again, for a code rollback. Deletes no data and keeps every new
-- table, column, index and function: they hold data (articles, portfolio
-- history, trade totals) and are ignored by the old code.
--
-- Not a migration: to run it in production, copy it into a new migration
-- (`npx supabase migration new rollback_performance_triggers`) so the
-- migration history stays the schema's source of truth.
begin;

-- Old code reads the row returned by every upsert; the skip-unchanged
-- triggers return none for identical replays and rescoring.
drop trigger if exists news_events_skip_unchanged on public.news_events;
drop trigger if exists signals_skip_unchanged on public.signals;

-- Restore history-on-insert so new signals get their first revision row,
-- as the old API's history endpoint expects.
create or replace function public.record_signal_history() returns trigger
language plpgsql set search_path = public as $$
begin
    if tg_op = 'INSERT' then
        insert into public.signal_history(signal_id, data) values (new.id, to_jsonb(new));
    elsif (to_jsonb(new) - 'updated_at') is distinct from (to_jsonb(old) - 'updated_at') then
        insert into public.signal_history(signal_id, data) values (new.id, to_jsonb(new));
    end if;
    return new;
end $$;
drop trigger if exists signal_history_after_update on public.signals;
drop trigger if exists signal_history_after_write on public.signals;
create trigger signal_history_after_write after insert or update on public.signals
for each row execute function public.record_signal_history();

commit;

-- Everything else stays compatible with the old code:
-- * pending_snapshot_events / pending_signal_events keep their signatures;
--   the awaiting flags are maintained by triggers, not by worker code.
-- * portfolio_trade_stats() returns the same JSON.
-- * Old workers do not set article_id or awaiting_features; new rows simply
--   stay unlinked / not queued for feature recovery, as before.
