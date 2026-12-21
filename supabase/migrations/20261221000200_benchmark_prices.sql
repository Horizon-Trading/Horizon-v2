-- Daily closing prices to compare the paper account with. Price only, in USD,
-- adjusted for splits but not for dividends.
create table public.benchmark_prices (
    symbol text not null,
    session_date date not null,
    close numeric not null check (close > 0),
    source text not null,
    updated_at timestamptz not null default now(),
    primary key (symbol, session_date)
);
alter table public.benchmark_prices enable row level security;
revoke all on public.benchmark_prices from anon, authenticated;
grant select, insert, update on public.benchmark_prices to service_role;
