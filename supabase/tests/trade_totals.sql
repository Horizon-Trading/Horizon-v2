-- Trigger-maintained totals must equal a full aggregate. Rolls back.
begin;
create function pg_temp.check_totals() returns void language plpgsql as $$
declare expected jsonb; actual jsonb := public.portfolio_trade_stats();
begin
    select jsonb_build_object('closed_trades', count(*) filter (where closed_at is not null),
        'winning_trades', count(*) filter (where closed_at is not null and realized_pnl > 0),
        'realized_pnl', coalesce(sum(realized_pnl), 0)) into expected from public.positions;
    if (actual->>'closed_trades')::bigint <> (expected->>'closed_trades')::bigint
       or (actual->>'winning_trades')::bigint <> (expected->>'winning_trades')::bigint
       or (actual->>'realized_pnl')::numeric <> (expected->>'realized_pnl')::numeric then
        raise exception 'totals % differ from aggregate %', actual, expected;
    end if;
end $$;

insert into public.news_events (id, provider, provider_event_id, ticker, title, url, published_at)
values ('00000000-0000-0000-0000-0000000000e1', 'test', 'tt-1', 'TTA', 'T', 'https://example.invalid', now());
insert into public.signals (id, news_event_id, ticker, score)
values ('00000000-0000-0000-0000-0000000000e2', '00000000-0000-0000-0000-0000000000e1', 'TTA', 50);
insert into public.orders (id, signal_id, client_order_id, ticker, purpose, side, quantity, status, reason)
values ('00000000-0000-0000-0000-0000000000e3', '00000000-0000-0000-0000-0000000000e2', 'tt-entry', 'TTA',
        'entry', 'buy', 2, 'filled', 'signal');
select pg_temp.check_totals();

insert into public.positions (entry_order_id, ticker, quantity, avg_entry_price, opened_at)
values ('00000000-0000-0000-0000-0000000000e3', 'TTA', 2, 10, now());
select pg_temp.check_totals();
update public.positions set realized_pnl = 4 where entry_order_id = '00000000-0000-0000-0000-0000000000e3';
select pg_temp.check_totals();  -- partial exit: P&L counted, not yet a closed trade
update public.positions set quantity = 0, realized_pnl = 7, closed_at = now()
where entry_order_id = '00000000-0000-0000-0000-0000000000e3';
select pg_temp.check_totals();
update public.positions set realized_pnl = -3 where entry_order_id = '00000000-0000-0000-0000-0000000000e3';
select pg_temp.check_totals();  -- correction turns a win into a loss
update public.positions set updated_at = now() where entry_order_id = '00000000-0000-0000-0000-0000000000e3';
select pg_temp.check_totals();
delete from public.positions where entry_order_id = '00000000-0000-0000-0000-0000000000e3';
select pg_temp.check_totals();
rollback;
