-- Rollback-only checks for normalized portfolio history and daily downsampling.
begin;
insert into public.portfolio_snapshots(captured_at, equity, cash, buying_power, trading_enabled) values
    ('2026-11-05T14:35:00Z', 100, 100, 100, false),
    ('2026-11-05T20:55:00Z', 101, 100, 100, false),
    ('2026-11-06T03:00:00Z', 102, 100, 100, false),  -- still Nov 5 in New York
    ('2026-11-06T15:00:00Z', 103, 100, 100, false);

do $$
declare days integer; last_equity numeric;
begin
    select count(*) into days from public.portfolio_daily_snapshots
        where trading_day between '2026-11-05' and '2026-11-06';
    if days <> 2 then raise exception 'expected two trading days, got %', days; end if;
    select equity into last_equity from public.portfolio_daily_snapshots where trading_day = '2026-11-05';
    if last_equity <> 102 then raise exception 'daily view must keep the last snapshot of the day'; end if;
    if (select count(*) from public.portfolio_snapshots where captured_at::date between '2026-11-05' and '2026-11-06') <> 4 then
        raise exception 'downsampling must not remove stored snapshots';
    end if;
end $$;

-- Replaying one broker observation updates it in place.
insert into public.portfolio_history(timeframe, observed_at, equity, profit_loss_pct, base_value, refreshed_at)
values ('1D', '2026-11-05T05:00:00Z', 100, 0, 100, '2026-11-05T21:00:00Z');
insert into public.portfolio_history(timeframe, observed_at, equity, profit_loss_pct, base_value, refreshed_at)
values ('1D', '2026-11-05T05:00:00Z', 100.5, 0.005, 100, '2026-11-06T21:00:00Z')
on conflict (timeframe, observed_at) do update set equity = excluded.equity,
    profit_loss_pct = excluded.profit_loss_pct, refreshed_at = excluded.refreshed_at;
do $$
begin
    if (select count(*) from public.portfolio_history where observed_at = '2026-11-05T05:00:00Z') <> 1
       or (select equity from public.portfolio_history where observed_at = '2026-11-05T05:00:00Z') <> 100.5 then
        raise exception 'portfolio history upsert must be idempotent';
    end if;
end $$;
rollback;
