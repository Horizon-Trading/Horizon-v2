-- Upserts of unchanged rows still write a new tuple, WAL and (for signals)
-- a detoasted copy of the analysis JSON. Stream replays re-send identical
-- news events, and rescoring often produces an identical signal apart from
-- updated_at. Skip those updates; the workers read skipped rows back.
create function public.skip_unchanged_update() returns trigger
language plpgsql set search_path = public as $$
declare
    -- Trigger arguments name columns ignored by the comparison (e.g. write
    -- timestamps). TG_ARGV is null when the trigger has no arguments.
    ignored text[] := coalesce(tg_argv, '{}');
begin
    if (to_jsonb(new) - ignored) = (to_jsonb(old) - ignored) then
        return null;
    end if;
    return new;
end $$;
revoke execute on function public.skip_unchanged_update() from public, anon, authenticated;

create trigger news_events_skip_unchanged before update on public.news_events
for each row execute function public.skip_unchanged_update();
create trigger signals_skip_unchanged before update on public.signals
for each row execute function public.skip_unchanged_update('updated_at');
