-- One row per broker portfolio-history observation instead of a full month of
-- history copied into every portfolio snapshot. Existing snapshots keep their
-- history JSON; nothing is deleted.
create table public.portfolio_history (
    timeframe text not null,
    observed_at timestamptz not null,
    equity numeric,
    profit_loss numeric,
    profit_loss_pct numeric,
    base_value numeric,
    -- Alpaca's profit_loss_pct is relative to the base of the request that
    -- returned it; rows sharing refreshed_at form one consistent series.
    refreshed_at timestamptz not null default now(),
    primary key (timeframe, observed_at)
);
create index portfolio_history_refreshed_idx on public.portfolio_history(timeframe, refreshed_at desc);
alter table public.portfolio_history enable row level security;
grant select, insert, update on table public.portfolio_history to service_role;

-- Backfill from stored snapshot history. For each observation keep the value
-- from the newest snapshot that reported it.
insert into public.portfolio_history
    (timeframe, observed_at, equity, profit_loss, profit_loss_pct, base_value, refreshed_at)
select distinct on (timeframe, observed_at)
       timeframe, observed_at, equity, profit_loss, profit_loss_pct, base_value, captured_at
from (
    select coalesce(s.history->>'timeframe', '1D') as timeframe,
           to_timestamp((t.value)::double precision) as observed_at,
           case when jsonb_typeof(s.history->'equity'->(t.i::int - 1)) = 'number'
                then (s.history->'equity'->>(t.i::int - 1))::numeric end as equity,
           case when jsonb_typeof(s.history->'profit_loss'->(t.i::int - 1)) = 'number'
                then (s.history->'profit_loss'->>(t.i::int - 1))::numeric end as profit_loss,
           case when jsonb_typeof(s.history->'profit_loss_pct'->(t.i::int - 1)) = 'number'
                then (s.history->'profit_loss_pct'->>(t.i::int - 1))::numeric end as profit_loss_pct,
           case when jsonb_typeof(s.history->'base_value') = 'number'
                then (s.history->>'base_value')::numeric end as base_value,
           s.captured_at
    from public.portfolio_snapshots s
    cross join lateral jsonb_array_elements_text(
        case when jsonb_typeof(s.history->'timestamp') = 'array' then s.history->'timestamp' else '[]'::jsonb end
    ) with ordinality as t(value, i)
    where s.history is not null and t.value ~ '^[0-9]+$'
) observations
order by timeframe, observed_at, captured_at desc;
