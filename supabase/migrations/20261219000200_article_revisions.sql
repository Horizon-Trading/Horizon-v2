-- Tell provider revisions apart from repeated deliveries, per ticker event as
-- well as per article, and keep the text a revision replaced.

-- Null on existing rows: the next delivery that carries a time is applied.
alter table public.news_events add column provider_updated_at timestamptz;

-- Same rule as news_articles_apply_revision. Updates that leave the text alone
-- (retry counters, work flags) keep provider_updated_at, so they always pass.
create function public.news_events_apply_revision() returns trigger
language plpgsql set search_path = public as $$
begin
    if old.provider_updated_at is not null
       and (new.provider_updated_at is null or new.provider_updated_at < old.provider_updated_at) then
        return null;  -- stale replay: keep the newer stored revision
    end if;
    return new;
end $$;
revoke execute on function public.news_events_apply_revision() from public, anon, authenticated;
create trigger news_events_apply_revision before update on public.news_events
for each row execute function public.news_events_apply_revision();

-- A redelivery with the same revision time is a duplicate even if the provider
-- formats the payload differently (its stream and history API do).
create or replace function public.news_articles_apply_revision() returns trigger
language plpgsql set search_path = public as $$
begin
    new.received_at := old.received_at;
    if old.provider_updated_at is not null
       and (new.provider_updated_at is null or new.provider_updated_at <= old.provider_updated_at) then
        return null;  -- duplicate or stale: keep the stored revision
    end if;
    if (to_jsonb(new) - 'updated_at') is not distinct from (to_jsonb(old) - 'updated_at') then
        return null;  -- identical replay: skip the write entirely
    end if;
    new.updated_at := now();
    return new;
end $$;

-- One row per replaced version. `data` is the article as it stood until
-- replaced_at. Revisions are rare, so ordinary deliveries write nothing here.
create table public.news_article_revisions (
    id bigint generated always as identity primary key,
    article_id uuid not null references public.news_articles(id),
    replaced_at timestamptz not null default now(),
    data jsonb not null
);
create index news_article_revisions_article_idx on public.news_article_revisions(article_id, replaced_at);
alter table public.news_article_revisions enable row level security;
revoke all on public.news_article_revisions from anon, authenticated;
grant select, insert on public.news_article_revisions to service_role;
grant usage, select on sequence public.news_article_revisions_id_seq to service_role;

create function public.record_article_revision() returns trigger
language plpgsql set search_path = public as $$
begin
    insert into public.news_article_revisions(article_id, data)
    values (old.id, to_jsonb(old) - array['id', 'created_at', 'updated_at']);
    return null;
end $$;
revoke execute on function public.record_article_revision() from public, anon, authenticated;
create trigger news_articles_record_revision after update on public.news_articles
for each row execute function public.record_article_revision();
