-- Read-only consistency checks after applying the performance migrations
-- (20261114000100 onward). Every row should report ok = true. Safe to run
-- in production; it reads full tables, so run it once, off-peak.
select 'every snapshot-less event is either pending or exhausted' as check_name,
       not exists (
           select 1 from public.news_events n
           where not n.awaiting_snapshot and n.snapshot_attempts < 5
             and not exists (select 1 from public.market_snapshots m where m.news_event_id = n.id)
       ) as ok
union all
select 'no event with a snapshot is still awaiting one',
       not exists (
           select 1 from public.news_events n
           where n.awaiting_snapshot and exists (select 1 from public.market_snapshots m where m.news_event_id = n.id))
union all
select 'no event with a signal is still awaiting one',
       not exists (
           select 1 from public.news_events n
           where n.awaiting_signal and exists (select 1 from public.signals s where s.news_event_id = n.id))
union all
select 'every Alpaca event with a snapshot but no signal is queued or exhausted',
       not exists (
           select 1 from public.news_events n
           where n.provider = 'alpaca' and not n.awaiting_signal and n.signal_attempts < 5
             and exists (select 1 from public.market_snapshots m where m.news_event_id = n.id)
             and not exists (select 1 from public.signals s where s.news_event_id = n.id))
union all
select 'every Alpaca event is linked to its article (after backfill)',
       not exists (select 1 from public.news_events where provider = 'alpaca' and article_id is null)
union all
select 'released event payloads are still available on the article',
       not exists (
           select 1 from public.news_events n join public.news_articles a on a.id = n.article_id
           where n.raw_data is null and a.raw_data is null and n.provider = 'alpaca')
union all
select 'trade totals equal a full aggregate',
       (select to_jsonb(t) - 'id' from public.portfolio_trade_totals t) = jsonb_build_object(
           'closed_trades', (select count(*) from public.positions where closed_at is not null),
           'winning_trades', (select count(*) from public.positions where closed_at is not null and realized_pnl > 0),
           'realized_pnl', (select coalesce(sum(realized_pnl), 0) from public.positions))
union all
select 'portfolio history covers the latest embedded snapshot history',
       not exists (
           select 1 from public.portfolio_snapshots s,
                lateral jsonb_array_elements_text(s.history -> 'timestamp') ts
           where s.id = (select id from public.portfolio_snapshots where history is not null
                         order by captured_at desc limit 1)
             and not exists (select 1 from public.portfolio_history h
                             where h.observed_at = to_timestamp(ts::double precision)));
