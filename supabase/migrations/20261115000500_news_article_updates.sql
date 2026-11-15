-- Replays of an article must not create rows (unique key) or rewrite it, and a
-- late, older replay must not overwrite a newer provider revision.
create function public.news_articles_apply_revision() returns trigger
language plpgsql set search_path = public as $$
begin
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
create trigger news_articles_apply_revision before update on public.news_articles
for each row execute function public.news_articles_apply_revision();
