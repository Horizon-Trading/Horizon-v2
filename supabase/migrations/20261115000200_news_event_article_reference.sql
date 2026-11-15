-- Ticker events reference their shared article. Nullable until historical
-- rows are backfilled in bounded batches (see backfill_news_articles).
alter table public.news_events
    add column article_id uuid references public.news_articles(id);
create index news_events_article_idx on public.news_events(article_id);
