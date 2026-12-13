-- Local benchmark data only. Never run against production.
-- Portfolio activity in the pre-optimization shape: a snapshot every minute
-- for :days days, each carrying the broker's one-month daily history, and
-- :trades closed trades. Run after representative_data.sql.
\if :{?days}
\else
\set days 7
\endif
\if :{?trades}
\else
\set trades 5000
\endif

begin;
insert into public.portfolio_snapshots (captured_at, equity, cash, buying_power, trading_enabled, broker_positions, history)
select timestamptz '2026-11-01' + make_interval(mins => m), 100000 + m % 500, 50000, 100000, true,
       (select jsonb_agg(jsonb_build_object('symbol', 'T' || p, 'qty', '10', 'market_value', '1000')) from generate_series(1, 5) p),
       jsonb_build_object('timeframe', '1D', 'base_value', 100000,
           'timestamp', (select jsonb_agg(1761955200 + d * 86400) from generate_series(1, 30) d),
           'equity', (select jsonb_agg(100000 + d * 10) from generate_series(1, 30) d),
           'profit_loss', (select jsonb_agg(d * 10) from generate_series(1, 30) d),
           'profit_loss_pct', (select jsonb_agg(d * 0.0001) from generate_series(1, 30) d))
from generate_series(1, :days * 1440) m;

insert into public.orders (signal_id, client_order_id, ticker, purpose, side, quantity, status,
                           filled_quantity, exposure_closed, reason, created_at)
select s.id, 'bench-' || s.id, s.ticker, 'entry', 'buy', 10, 'filled', 10, true, 'qualifying_signal', s.created_at
from public.signals s order by s.created_at limit :trades;

insert into public.positions (entry_order_id, ticker, quantity, avg_entry_price, realized_pnl, opened_at, closed_at)
select o.id, o.ticker, 0, 100, ((hashtext(o.client_order_id) % 200) - 90) / 10.0, o.created_at, o.created_at + interval '1 day'
from public.orders o where o.client_order_id like 'bench-%';
commit;

vacuum analyze public.portfolio_snapshots, public.orders, public.positions;
