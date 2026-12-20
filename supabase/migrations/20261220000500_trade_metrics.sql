-- Totals for closed trades after fees. A partly closed position is not a closed
-- trade yet, so its result so far is only in realized_pnl.
alter table public.portfolio_trade_totals
    add column closed_gross_pnl numeric not null default 0,
    add column closed_net_pnl numeric not null default 0,
    add column net_gains numeric not null default 0,       -- sum of winning trades
    add column net_losses numeric not null default 0,      -- sum of losing trades, positive
    add column trades_without_fees bigint not null default 0;

-- This position's contribution to every total.
create function public.trade_contribution(p public.positions) returns public.portfolio_trade_totals
language sql immutable set search_path = public as $$
    select true, c::int::bigint, (c and p.net_pnl > 0)::int::bigint, p.realized_pnl,
           case when c then p.realized_pnl else 0 end, case when c then p.net_pnl else 0 end,
           case when c then greatest(p.net_pnl, 0) else 0 end, case when c then greatest(-p.net_pnl, 0) else 0 end,
           (c and not p.fees_known)::int::bigint
    from (select p.closed_at is not null as c) as state;
$$;
revoke execute on function public.trade_contribution(public.positions) from public, anon, authenticated;

create or replace function public.apply_trade_totals() returns trigger
language plpgsql security definer set search_path = public as $$
declare
    was public.portfolio_trade_totals;
    now_is public.portfolio_trade_totals;
begin
    -- A null row contributes nothing.
    if tg_op in ('UPDATE', 'DELETE') then was := public.trade_contribution(old); end if;
    if tg_op in ('INSERT', 'UPDATE') then now_is := public.trade_contribution(new); end if;
    if was is not distinct from now_is then return null; end if;
    update public.portfolio_trade_totals set
        closed_trades = closed_trades + coalesce(now_is.closed_trades, 0) - coalesce(was.closed_trades, 0),
        winning_trades = winning_trades + coalesce(now_is.winning_trades, 0) - coalesce(was.winning_trades, 0),
        realized_pnl = realized_pnl + coalesce(now_is.realized_pnl, 0) - coalesce(was.realized_pnl, 0),
        closed_gross_pnl = closed_gross_pnl + coalesce(now_is.closed_gross_pnl, 0) - coalesce(was.closed_gross_pnl, 0),
        closed_net_pnl = closed_net_pnl + coalesce(now_is.closed_net_pnl, 0) - coalesce(was.closed_net_pnl, 0),
        net_gains = net_gains + coalesce(now_is.net_gains, 0) - coalesce(was.net_gains, 0),
        net_losses = net_losses + coalesce(now_is.net_losses, 0) - coalesce(was.net_losses, 0),
        trades_without_fees = trades_without_fees + coalesce(now_is.trades_without_fees, 0) - coalesce(was.trades_without_fees, 0)
    where id;
    return null;
end $$;

drop trigger positions_trade_totals on public.positions;
create trigger positions_trade_totals
after insert or update of closed_at, realized_pnl, fees, fees_known or delete on public.positions
for each row execute function public.apply_trade_totals();

update public.portfolio_trade_totals set
    (closed_trades, winning_trades, realized_pnl, closed_gross_pnl, closed_net_pnl, net_gains, net_losses, trades_without_fees)
    = (select coalesce(sum((c).closed_trades), 0), coalesce(sum((c).winning_trades), 0), coalesce(sum((c).realized_pnl), 0),
              coalesce(sum((c).closed_gross_pnl), 0), coalesce(sum((c).closed_net_pnl), 0), coalesce(sum((c).net_gains), 0),
              coalesce(sum((c).net_losses), 0), coalesce(sum((c).trades_without_fees), 0)
       from (select public.trade_contribution(p) as c from public.positions p) contributions)
where id;

-- Keeps the keys the previous API reads and adds the new totals.
create or replace function public.portfolio_trade_stats() returns jsonb
language sql stable security invoker set search_path = public as $$
    select to_jsonb(t) - 'id' from public.portfolio_trade_totals t;
$$;
