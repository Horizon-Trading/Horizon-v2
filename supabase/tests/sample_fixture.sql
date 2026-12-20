-- Loads supabase/fixtures/sample.sql twice and checks that nothing is duplicated.
-- Unlike the other suites it leaves the sample in place, so use a local or
-- disposable database, and run it with psql -f so the relative path resolves.
\set ON_ERROR_STOP on
create temporary view sample_counts as
select (select count(*) from public.news_articles) as articles, (select count(*) from public.news_events) as events,
       (select count(*) from public.market_snapshots) as snapshots, (select count(*) from public.signals) as signals,
       (select count(*) from public.signal_history) as history, (select count(*) from public.orders) as orders,
       (select count(*) from public.executions) as executions, (select count(*) from public.positions) as positions,
       public.portfolio_trade_stats() as stats;

\ir ../fixtures/sample.sql
create temporary table first_run as select * from sample_counts;
\ir ../fixtures/sample.sql

do $$
declare
    entry constant uuid := '5a3b1e00-0005-4000-8000-000000000011';
begin
    if (select f from first_run f) is distinct from (select c from sample_counts c) then
        raise exception 'second run changed counts: % then %', (select f from first_run f), (select c from sample_counts c);
    end if;
    if (select count(*) from public.news_articles where provider = 'sample') <> 1
       or (select array_agg(ticker order by ticker) from public.news_events where provider = 'sample')
          is distinct from array['XMPLA', 'XMPLB'] then
        raise exception 'expected one article affecting two tickers';
    end if;
    if exists (select 1 from public.news_events e where e.provider = 'sample' and public.processing_state(e) <> 'complete') then
        raise exception 'sample events must not look like pending work';
    end if;
    if (select count(*) from public.signals s join public.news_events e on e.id = s.news_event_id
        where e.provider = 'sample' and s.analysis->>'direction' = 'watch'
          and not exists (select 1 from public.orders o where o.signal_id = s.id)) <> 1 then
        raise exception 'expected one skipped signal';
    end if;
    if not exists (select 1 from public.positions where entry_order_id = entry and quantity = 0
                   and realized_pnl = 20 and net_pnl = 18 and closed_at = '2026-10-12T13:31:02Z') then
        raise exception 'expected one closed trade with a net profit of 18';
    end if;
    if (select count(*) from public.executions x join public.orders o on o.id = x.order_id
        where o.id = entry or o.entry_order_id = entry) <> 2
       or exists (select 1 from public.orders where (id = entry or entry_order_id = entry) and not exposure_closed) then
        raise exception 'expected two fills and no open exposure';
    end if;
end $$;
