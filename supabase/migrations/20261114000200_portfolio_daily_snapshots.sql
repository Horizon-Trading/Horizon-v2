-- Downsampled read path for portfolio snapshots. Historical rows are retained
-- in full (no deletion); consumers that only need one observation per New
-- York trading day read this view instead of every intraday snapshot.
create view public.portfolio_daily_snapshots with (security_invoker = true) as
select distinct on (trading_day)
       trading_day, id, captured_at, equity, cash, buying_power, trading_enabled
from (
    select (captured_at at time zone 'America/New_York')::date as trading_day, *
    from public.portfolio_snapshots
) snapshots
order by trading_day, captured_at desc;

revoke all on public.portfolio_daily_snapshots from public, anon, authenticated;
grant select on public.portfolio_daily_snapshots to service_role;
