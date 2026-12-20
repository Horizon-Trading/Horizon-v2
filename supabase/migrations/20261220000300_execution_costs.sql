-- Separate costs from recorded fills. The broker's fill price is stored as it is;
-- a fee is subtracted once per order that filled. Null means the fee is unknown.
alter table public.orders
    add column fee numeric check (fee >= 0),
    add column fee_source text check (fee_source in ('modeled', 'broker')),
    add column reference_price numeric check (reference_price > 0),  -- last trade when the order was decided
    add constraint orders_fee_has_source check ((fee is null) = (fee_source is null));

alter table public.positions
    add column fees numeric not null default 0,
    add column fees_known boolean not null default false,
    add column net_pnl numeric generated always as (realized_pnl - fees) stored;

-- As before, plus the fees of the entry and its exits.
create or replace function public.apply_paper_order_state(
    local_order_id uuid, broker_id text, broker_status text,
    cumulative_quantity numeric, average_price numeric, broker_timestamp timestamptz
) returns void language plpgsql set search_path=public as $$
declare
    previous public.orders;
    entry public.orders;
    entry_id uuid;
    sold numeric;
    proceeds numeric;
    remaining numeric;
    delta_qty numeric;
    delta_notional numeric;
    known_fees numeric;
    all_known boolean;
begin
    select * into strict previous from public.orders where id=local_order_id for update;
    entry_id := case when previous.purpose='entry' then previous.id else previous.entry_order_id end;
    perform 1 from public.orders where id=entry_id for update;
    if cumulative_quantity is null or cumulative_quantity<0 or cumulative_quantity::text in ('NaN','Infinity','-Infinity')
       or broker_timestamp is null then raise exception 'invalid broker state'; end if;
    if previous.broker_updated_at is not null and broker_timestamp < previous.broker_updated_at then return; end if;
    if previous.broker_order_id is not null and previous.broker_order_id<>broker_id then raise exception 'broker order identity changed'; end if;
    if cumulative_quantity < previous.filled_quantity or cumulative_quantity > previous.quantity then raise exception 'invalid cumulative fill'; end if;
    if cumulative_quantity > 0 and (average_price is null or average_price<=0) then raise exception 'missing fill price'; end if;
    delta_qty := cumulative_quantity-previous.filled_quantity;
    if delta_qty>0 then
        delta_notional := cumulative_quantity*average_price-previous.filled_quantity*coalesce(previous.filled_avg_price,0);
        if delta_notional<=0 then raise exception 'invalid fill notional'; end if;
        insert into public.executions(order_id,cumulative_quantity,quantity,price)
        values(local_order_id,cumulative_quantity,delta_qty,delta_notional/delta_qty)
        on conflict on constraint executions_order_id_cumulative_quantity_key do nothing;
    end if;
    update public.orders set broker_order_id=broker_id,status=broker_status,
        filled_quantity=cumulative_quantity,filled_avg_price=average_price,
        broker_updated_at=broker_timestamp,error=null,updated_at=now(),
        exposure_closed=case when purpose='exit' then broker_status in ('filled','canceled','expired','rejected') else exposure_closed end
        where id=local_order_id;
    select * into strict entry from public.orders where id=entry_id;
    select coalesce(sum(filled_quantity),0),coalesce(sum(filled_quantity*filled_avg_price),0)
        into sold,proceeds from public.orders where entry_order_id=entry_id and purpose='exit';
    remaining := entry.filled_quantity-sold;
    if remaining<0 then raise exception 'exit fills exceed entry fills'; end if;
    -- Recalculated from the orders each time, so a replay never adds a fee twice.
    select coalesce(sum(fee),0),coalesce(bool_and(fee is not null),false) into known_fees,all_known
        from public.orders where filled_quantity>0 and (id=entry_id or entry_order_id=entry_id);
    if entry.filled_quantity>0 then
        insert into public.positions(entry_order_id,ticker,quantity,avg_entry_price,realized_pnl,opened_at,closed_at,fees,fees_known)
        values(entry_id,entry.ticker,remaining,entry.filled_avg_price,
            proceeds-sold*entry.filled_avg_price,coalesce(entry.broker_updated_at,entry.created_at),
            case when remaining=0 then now() else null end,known_fees,all_known)
        on conflict(entry_order_id) do update set quantity=excluded.quantity,
            avg_entry_price=excluded.avg_entry_price,realized_pnl=excluded.realized_pnl,
            closed_at=case when excluded.quantity=0 then coalesce(positions.closed_at,excluded.closed_at) else null end,
            fees=excluded.fees,fees_known=excluded.fees_known,updated_at=now();
    end if;
    update public.orders set exposure_closed=(remaining=0 and entry.status in ('filled','canceled','expired','rejected')) where id=entry_id;
end $$;
