-- Follow each signal to either a skip reason or an order's full lifecycle.

-- The strategy version that produced the order. Null on earlier orders.
alter table public.orders add column strategy_version text;

-- Why the trader did not order a signal. Holds the latest reason; a signal that
-- is ordered later keeps this row, and its order takes precedence.
create table public.trade_skips (
    signal_id uuid primary key references public.signals(id) on delete cascade,
    reason text not null,
    decided_at timestamptz not null default now()
);

-- One row per change of an order's status or filled quantity, from the time this
-- migration runs. Fill prices are in executions.
create table public.order_events (
    id bigint generated always as identity primary key,
    order_id uuid not null references public.orders(id),
    status text not null,
    filled_quantity numeric not null,
    occurred_at timestamptz not null
);
create index order_events_order_idx on public.order_events(order_id, id);

create function public.record_order_event() returns trigger
language plpgsql set search_path = public as $$
begin
    insert into public.order_events(order_id, status, filled_quantity, occurred_at)
    values (new.id, new.status, new.filled_quantity,
            case when tg_op = 'INSERT' then new.created_at else coalesce(new.broker_updated_at, now()) end);
    return null;
end $$;
revoke execute on function public.record_order_event() from public, anon, authenticated;
create trigger orders_record_created after insert on public.orders
for each row execute function public.record_order_event();
create trigger orders_record_change after update on public.orders
for each row when ((old.status, old.filled_quantity) is distinct from (new.status, new.filled_quantity))
execute function public.record_order_event();

-- Cash effect of every fill. Executions are unique per order and cumulative
-- quantity, so replaying a broker state adds nothing here.
create view public.order_cash_movements with (security_invoker = true) as
select x.id as execution_id, x.order_id, o.ticker, x.observed_at,
       case when o.side = 'sell' then x.quantity * x.price else -x.quantity * x.price end as amount
from public.executions x join public.orders o on o.id = x.order_id;

-- Records one reason for recent signals the trader could not look at one by one
-- (trading disabled, market closed). Keeps any reason already recorded.
create function public.record_trade_skips(skip_reason text, since timestamptz) returns void
language sql security invoker set search_path = public as $$
    insert into public.trade_skips(signal_id, reason)
    select s.id, skip_reason from public.signals s
    where s.created_at >= since
      and not exists (select 1 from public.orders o where o.signal_id = s.id)
    on conflict (signal_id) do nothing;
$$;
revoke execute on function public.record_trade_skips(text, timestamptz) from public, anon, authenticated;
grant execute on function public.record_trade_skips(text, timestamptz) to service_role;

alter table public.trade_skips enable row level security;
alter table public.order_events enable row level security;
revoke all on public.trade_skips, public.order_events, public.order_cash_movements from public, anon, authenticated;
grant select, insert, update on public.trade_skips to service_role;
grant select, insert on public.order_events to service_role;
grant usage, select on sequence public.order_events_id_seq to service_role;
grant select on public.order_cash_movements to service_role;
