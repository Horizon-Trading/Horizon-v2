-- One row per provider article. Ticker-specific processing stays in
-- news_events; article-level content and the raw provider payload live here.
create table public.news_articles (
    id uuid primary key default gen_random_uuid(),
    provider text not null,
    provider_article_id text not null,
    title text not null,
    url text not null,
    summary text,
    event_type text,
    source text,
    author text,
    symbols text[] not null default '{}',
    published_at timestamptz not null,
    provider_updated_at timestamptz,
    raw_data jsonb,
    received_at timestamptz not null default now(),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint news_articles_provider_article_unique unique (provider, provider_article_id)
);
alter table public.news_articles enable row level security;
grant select, insert, update on table public.news_articles to service_role;
