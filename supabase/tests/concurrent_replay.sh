#!/bin/sh
# Delivers a two-ticker article from eight sessions at once, for ten articles.
# Half send the original and half a revision, using the workers' upserts.
# Leaves its rows behind: use a disposable database.
# Usage: supabase/tests/concurrent_replay.sh "postgresql://..." (or PG* variables)
set -eu
run() { psql -X -q -v ON_ERROR_STOP=1 ${DATABASE:+-d "$DATABASE"} "$@"; }
DATABASE=${1:-}

deliver() {
  run -v article="$1" -v title="$2" -v revised="$3" <<'SQL'
insert into public.news_articles as a (provider, provider_article_id, title, url, published_at, provider_updated_at, symbols, received_at)
values ('concurrent', :'article', :'title', 'u', '2026-12-01T15:00:00Z', :'revised', '{AAA,BBB}', clock_timestamp())
on conflict (provider, provider_article_id) do update
set title = excluded.title, provider_updated_at = excluded.provider_updated_at, received_at = excluded.received_at;
insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at, provider_updated_at, article_id, received_at)
select 'concurrent', :'article', ticker, :'title', 'u', '2026-12-01T15:00:00Z', :'revised', a.id, clock_timestamp()
from public.news_articles a, unnest(array['AAA', 'BBB']) as ticker
where a.provider = 'concurrent' and a.provider_article_id = :'article'
on conflict (provider, provider_event_id, ticker) do update
set title = excluded.title, provider_updated_at = excluded.provider_updated_at, received_at = excluded.received_at;
insert into public.market_snapshots (news_event_id, ticker, price)
select id, ticker, 10 from public.news_events where provider = 'concurrent' and provider_event_id = :'article' order by ticker
on conflict (news_event_id) do nothing;
insert into public.signals (news_event_id, market_snapshot_id, ticker, score, updated_at)
select e.id, m.id, e.ticker, 30, clock_timestamp() from public.news_events e join public.market_snapshots m on m.news_event_id = e.id
where e.provider = 'concurrent' and e.provider_event_id = :'article' order by e.ticker
on conflict (news_event_id) do update set score = excluded.score, updated_at = excluded.updated_at;
SQL
}

for article in 1 2 3 4 5 6 7 8 9 10; do
  deliver "$article" Original 2026-12-01T15:00:00Z
  pids=
  for session in 1 2 3 4; do
    deliver "$article" Original 2026-12-01T15:00:00Z & pids="$pids $!"
    deliver "$article" Revised 2026-12-01T15:05:00Z & pids="$pids $!"
  done
  for pid in $pids; do wait "$pid"; done
done

run <<'SQL'
do $$
begin
    if (select count(*) from public.news_articles where provider = 'concurrent' and title = 'Revised') <> 10
       or (select count(*) from public.news_events where provider = 'concurrent' and title = 'Revised') <> 20
       or (select count(*) from public.news_events where provider = 'concurrent') <> 20 then
        raise exception 'expected ten revised articles with two tickers each';
    end if;
    if (select count(*) from public.market_snapshots m join public.news_events e on e.id = m.news_event_id where e.provider = 'concurrent') <> 20
       or (select count(*) from public.signals s join public.news_events e on e.id = s.news_event_id where e.provider = 'concurrent') <> 20 then
        raise exception 'retries created duplicate or missing snapshots or signals';
    end if;
    if (select count(*) from public.news_article_revisions r join public.news_articles a on a.id = r.article_id
        where a.provider = 'concurrent' and r.data->>'title' = 'Original') <> 10
       or (select count(*) from public.news_article_revisions r join public.news_articles a on a.id = r.article_id
           where a.provider = 'concurrent') <> 10 then
        raise exception 'each replaced version should be kept exactly once';
    end if;
end $$;
SQL
echo "concurrent replay ok"
