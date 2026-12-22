-- Everything the performance page needs for one period, read in one statement so
-- that its totals agree. Days are New York days and both ends are included.
-- Version 'unversioned' means records from before versions were stored.

create function public.day_start(day date) returns timestamptz
language sql stable set search_path = public as $$ select day::timestamp at time zone 'America/New_York' $$;

create function public.performance_positions(from_day date, to_day date, version text default null)
returns setof public.positions
language sql stable security invoker set search_path = public as $$
    select p.* from public.positions p join public.orders o on o.id = p.entry_order_id
    where p.closed_at >= public.day_start(from_day) and p.closed_at < public.day_start(to_day + 1)
      and (version is null or coalesce(o.strategy_version, 'unversioned') = version);
$$;

create function public.performance_summary(from_day date, to_day date, version text default null) returns jsonb
language sql stable security invoker set search_path = public as $$
    select jsonb_build_object(
        -- The last snapshot of each day, found with one index lookup per day.
        'days', (select coalesce(jsonb_agg(to_jsonb(s) || jsonb_build_object('trading_day', d.day::date) order by d.day), '[]')
                 from generate_series(from_day, to_day, interval '1 day') d(day)
                 cross join lateral (
                     select captured_at, equity, cash, holdings, stale_marks, missing_marks
                     from public.portfolio_snapshots
                     where captured_at >= public.day_start(d.day::date) and captured_at < public.day_start(d.day::date + 1)
                     order by captured_at desc limit 1) s),
        'flows', (select coalesce(jsonb_agg(jsonb_build_object('occurred_on', occurred_on, 'amount', amount)), '[]')
                  from public.account_cash_flows where occurred_on between from_day and to_day),
        -- Fees from before the period reduce its first value.
        'fees', (select coalesce(jsonb_agg(f), '[]') from (
                    select greatest(trading_day, from_day) as trading_day, sum(amount) as amount
                    from public.modeled_fees_daily where trading_day <= to_day group by 1) f),
        'trades', (select jsonb_build_object(
                    'closed_trades', coalesce(sum((c).closed_trades), 0), 'winning_trades', coalesce(sum((c).winning_trades), 0),
                    'closed_gross_pnl', coalesce(sum((c).closed_gross_pnl), 0), 'closed_net_pnl', coalesce(sum((c).closed_net_pnl), 0),
                    'net_gains', coalesce(sum((c).net_gains), 0), 'net_losses', coalesce(sum((c).net_losses), 0),
                    'trades_without_fees', coalesce(sum((c).trades_without_fees), 0))
                   from (select public.trade_contribution(p) as c
                         from public.performance_positions(from_day, to_day, version) p) t),
        'signals', (select coalesce(jsonb_agg(g), '[]') from public.signal_outcome_groups(
                        public.day_start(from_day), public.day_start(to_day + 1), version) g),
        -- Every version seen in the period, whichever one is selected.
        'versions', (select coalesce(jsonb_agg(v order by v), '[]') from (
                        select strategy_version as v from public.signal_outcomes
                        where available_at >= public.day_start(from_day) and available_at < public.day_start(to_day + 1)
                        union
                        select coalesce(o.strategy_version, 'unversioned')
                        from public.performance_positions(from_day, to_day) p join public.orders o on o.id = p.entry_order_id) x));
$$;

create function public.performance_trades(from_day date, to_day date, version text, row_limit integer, row_offset integer)
returns table (entry_order_id uuid, signal_id uuid, ticker text, strategy_version text, opened_at timestamptz, closed_at timestamptz,
               realized_pnl numeric, fees numeric, fees_known boolean, net_pnl numeric)
language sql stable security invoker set search_path = public as $$
    select p.entry_order_id, o.signal_id, p.ticker, o.strategy_version, p.opened_at, p.closed_at, p.realized_pnl, p.fees, p.fees_known, p.net_pnl
    from public.performance_positions(from_day, to_day, version) p join public.orders o on o.id = p.entry_order_id
    order by p.closed_at desc, p.entry_order_id limit least(row_limit, 100) offset row_offset;
$$;

create function public.performance_signals(from_day date, to_day date, version text, row_limit integer, row_offset integer)
returns table (signal_id uuid, ticker text, strategy_version text, direction text, available_at timestamptz, status text, traded boolean,
               reference_date date, outcome_date date, return_fraction double precision)
language sql stable security invoker set search_path = public as $$
    select o.signal_id, s.ticker, o.strategy_version, coalesce(o.direction, 'unknown'), o.available_at, o.status,
           exists (select 1 from public.orders t where t.signal_id = o.signal_id and t.purpose = 'entry' and t.filled_quantity > 0),
           o.reference_date, o.outcome_date, o.return_fraction
    from public.signal_outcomes o join public.signals s on s.id = o.signal_id
    where o.available_at >= public.day_start(from_day) and o.available_at < public.day_start(to_day + 1)
      and (version is null or o.strategy_version = version)
    order by o.available_at desc, o.signal_id limit least(row_limit, 100) offset row_offset;
$$;

revoke execute on function public.day_start(date), public.performance_positions(date, date, text),
    public.performance_summary(date, date, text), public.performance_trades(date, date, text, integer, integer),
    public.performance_signals(date, date, text, integer, integer) from public, anon, authenticated;
grant execute on function public.trade_contribution(public.positions), public.day_start(date),
    public.performance_positions(date, date, text), public.performance_summary(date, date, text),
    public.performance_trades(date, date, text, integer, integer),
    public.performance_signals(date, date, text, integer, integer) to service_role;
