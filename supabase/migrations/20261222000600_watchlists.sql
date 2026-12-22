-- Watchlists belong to one account. The API reads and writes them with the owner
-- taken from the session; the composite key makes the database refuse a ticker
-- whose owner is not the owner of the list.
create table public.watchlists (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null references auth.users(id) on delete cascade,
    name text not null check (name = btrim(name) and char_length(name) between 1 and 60),
    created_at timestamptz not null default now(),
    unique (id, owner_id)
);
create unique index watchlists_owner_name_idx on public.watchlists(owner_id, lower(name));

create table public.watchlist_tickers (
    watchlist_id uuid not null,
    owner_id uuid not null,
    ticker text not null check (ticker ~ '^[A-Z][A-Z0-9.-]{0,14}$'),
    added_at timestamptz not null default now(),
    primary key (watchlist_id, ticker),
    foreign key (watchlist_id, owner_id) references public.watchlists(id, owner_id) on delete cascade
);
create index watchlist_tickers_ticker_idx on public.watchlist_tickers(ticker);

-- Keeps one account from growing without bound. The lock on the parent row makes
-- the count right when requests arrive together.
create function public.limit_watchlists() returns trigger
language plpgsql set search_path = public as $$
begin
    if tg_table_name = 'watchlists' then
        perform pg_advisory_xact_lock(hashtextextended('watchlists:' || new.owner_id, 0));
        if (select count(*) from public.watchlists where owner_id = new.owner_id) >= 20 then
            raise exception 'An account can have 20 watchlists' using errcode = 'P0001', hint = 'limit';
        end if;
    else
        perform 1 from public.watchlists where id = new.watchlist_id for update;
        if not exists (select 1 from public.watchlist_tickers where watchlist_id = new.watchlist_id and ticker = new.ticker)
           and (select count(*) from public.watchlist_tickers where watchlist_id = new.watchlist_id) >= 100 then
            raise exception 'A watchlist can have 100 symbols' using errcode = 'P0001', hint = 'limit';
        end if;
    end if;
    return new;
end $$;
revoke execute on function public.limit_watchlists() from public, anon, authenticated;
create trigger watchlists_limit before insert on public.watchlists for each row execute function public.limit_watchlists();
create trigger watchlist_tickers_limit before insert on public.watchlist_tickers for each row execute function public.limit_watchlists();

alter table public.watchlists enable row level security;
alter table public.watchlist_tickers enable row level security;
revoke all on public.watchlists, public.watchlist_tickers from anon, authenticated;
grant select, insert, update, delete on public.watchlists to service_role;
grant select, insert, delete on public.watchlist_tickers to service_role;
