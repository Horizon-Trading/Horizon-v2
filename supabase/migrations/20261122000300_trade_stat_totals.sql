-- portfolio_trade_stats() aggregated every position on each dashboard load,
-- so its cost grew with trade history. Positions change only on fills, so
-- the totals are kept in one row by a trigger and the function reads it.
create table public.portfolio_trade_totals (
    id boolean primary key default true check (id),
    closed_trades bigint not null default 0,
    winning_trades bigint not null default 0,
    realized_pnl numeric not null default 0
);
alter table public.portfolio_trade_totals enable row level security;
revoke all on public.portfolio_trade_totals from anon, authenticated;
grant select on public.portfolio_trade_totals to service_role;

insert into public.portfolio_trade_totals (closed_trades, winning_trades, realized_pnl)
select count(*) filter (where closed_at is not null),
       count(*) filter (where closed_at is not null and realized_pnl > 0),
       coalesce(sum(realized_pnl), 0)
from public.positions;

create function public.apply_trade_totals() returns trigger
language plpgsql security definer set search_path = public as $$
declare
    closed bigint := 0;
    wins bigint := 0;
    pnl numeric := 0;
begin
    if tg_op in ('UPDATE', 'DELETE') then
        closed := closed - (old.closed_at is not null)::int;
        wins := wins - (old.closed_at is not null and old.realized_pnl > 0)::int;
        pnl := pnl - coalesce(old.realized_pnl, 0);
    end if;
    if tg_op in ('INSERT', 'UPDATE') then
        closed := closed + (new.closed_at is not null)::int;
        wins := wins + (new.closed_at is not null and new.realized_pnl > 0)::int;
        pnl := pnl + coalesce(new.realized_pnl, 0);
    end if;
    -- Unchanged contributions (most position updates) write nothing.
    if closed <> 0 or wins <> 0 or pnl <> 0 then
        update public.portfolio_trade_totals
        set closed_trades = closed_trades + closed, winning_trades = winning_trades + wins,
            realized_pnl = realized_pnl + pnl
        where id;
    end if;
    return null;
end $$;
revoke execute on function public.apply_trade_totals() from public, anon, authenticated;

create trigger positions_trade_totals
after insert or update of closed_at, realized_pnl or delete on public.positions
for each row execute function public.apply_trade_totals();

create or replace function public.portfolio_trade_stats() returns jsonb
language sql stable security invoker set search_path = public as $$
    select jsonb_build_object('closed_trades', closed_trades, 'winning_trades', winning_trades,
                              'realized_pnl', realized_pnl)
    from public.portfolio_trade_totals;
$$;
