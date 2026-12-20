-- Check the broker's equity against cash plus marked holdings, and keep deposits
-- and withdrawals apart from trading results.

-- Null on earlier snapshots, which did not record how holdings were priced.
alter table public.portfolio_snapshots
    add column holdings numeric,       -- null when a holding had no price at all
    add column stale_marks integer,    -- holdings priced with an old or undated price
    add column missing_marks integer;  -- holdings without any price

-- Money moved into (positive) or out of (negative) the account.
create table public.account_cash_flows (
    id text primary key,  -- broker activity id
    kind text not null,
    occurred_on date not null,
    amount numeric not null check (amount <> 0),
    recorded_at timestamptz not null default now()
);
create index account_cash_flows_date_idx on public.account_cash_flows(occurred_on);
alter table public.account_cash_flows enable row level security;
revoke all on public.account_cash_flows from anon, authenticated;
grant select, insert, update on public.account_cash_flows to service_role;

create or replace view public.portfolio_daily_snapshots with (security_invoker = true) as
select distinct on (trading_day)
       trading_day, id, captured_at, equity, cash, buying_power, trading_enabled,
       holdings, stale_marks, missing_marks
from (
    select (captured_at at time zone 'America/New_York')::date as trading_day, *
    from public.portfolio_snapshots
) snapshots
order by trading_day, captured_at desc;

-- The broker's cash never includes assumed fees, so they are subtracted by day.
create view public.modeled_fees_daily with (security_invoker = true) as
select (coalesce(broker_updated_at, updated_at) at time zone 'America/New_York')::date as trading_day, sum(fee) as amount
from public.orders
where fee_source = 'modeled' and fee > 0 and filled_quantity > 0
group by 1;
revoke all on public.modeled_fees_daily from public, anon, authenticated;
grant select on public.modeled_fees_daily to service_role;
