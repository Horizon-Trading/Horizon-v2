-- Indexes for frequently executed queries, chosen from their plans
-- (docs/database-performance.md, sections 45-46).

-- Trading cycle: all orders for open positions' entries in one lookup.
create index orders_entry_order_idx on public.orders(entry_order_id) where entry_order_id is not null;

-- Reconciliation each cycle: open exposure in creation order. Closed
-- exposure (all of history) is excluded from the index.
create index orders_open_exposure_idx on public.orders(created_at, id) where not exposure_closed;

-- /portfolio/trades: closed positions, newest first.
create index positions_closed_idx on public.positions(closed_at desc, entry_order_id)
    where closed_at is not null;

-- Feeds order by (time desc, id); a matching composite index returns rows in
-- order without a sort step and supports keyset pagination.
create index news_events_feed_idx on public.news_events(published_at desc, id);
drop index if exists public.news_events_published_at_idx;
create index signals_feed_idx on public.signals(created_at desc, id);
drop index if exists public.signals_created_at_idx;
