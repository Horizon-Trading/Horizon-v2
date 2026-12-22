-- Filtered signal list, newest first, with what happened to each signal.

create index signals_ticker_feed_idx on public.signals(ticker, created_at desc, id);
drop index public.signals_ticker_idx;  -- covered by the index above
create index signals_direction_feed_idx on public.signals((analysis->>'direction'), created_at desc, id);

-- Only the filters in use are added, so each combination gets its own plan.
-- (after_time, after_id) is the last row of the previous page.
create function public.signal_feed(row_limit integer, ticker_filter text default null, from_day date default null, to_day date default null,
                                   direction_filter text default null, min_score double precision default null,
                                   after_time timestamptz default null, after_id uuid default null, row_offset integer default 0)
returns setof jsonb
language plpgsql stable security invoker set search_path = public as $$
declare
    conditions text := '';
begin
    if ticker_filter is not null then conditions := conditions || ' and s.ticker = $2'; end if;
    if from_day is not null then conditions := conditions || ' and s.created_at >= public.day_start($3)'; end if;
    if to_day is not null then conditions := conditions || ' and s.created_at < public.day_start($4 + 1)'; end if;
    if direction_filter is not null then conditions := conditions || ' and s.analysis->>''direction'' = $5'; end if;
    if min_score is not null then conditions := conditions || ' and s.score >= $6'; end if;
    if after_time is not null then
        -- The first bound uses the index; the second only separates equal times.
        conditions := conditions || ' and s.created_at <= $7 and (s.created_at < $7 or s.id > $8)';
    end if;
    return query execute '
        with page as materialized (
            select s.id, s.created_at from public.signals s where true' || conditions || '
            order by s.created_at desc, s.id limit $1 offset $9)
        select jsonb_build_object(
            ''id'', s.id, ''news_event_id'', s.news_event_id, ''market_snapshot_id'', s.market_snapshot_id, ''ticker'', s.ticker,
            ''score'', s.score, ''confidence'', s.confidence, ''expected_return'', s.expected_return,
            ''probability_profit'', s.probability_profit, ''model_version'', s.model_version, ''created_at'', s.created_at,
            ''updated_at'', s.updated_at, ''direction'', s.analysis->>''direction'',
            ''trade_state'', case when t.filled_quantity > 0 then ''traded'' when t.id is not null then ''ordered''
                                when k.signal_id is not null then ''skipped'' else ''not_evaluated'' end,
            ''outcome'', case when o.signal_id is not null then
                jsonb_build_object(''status'', o.status, ''return_fraction'', o.return_fraction) end,
            ''news_event'', case when e.id is not null then jsonb_build_object(''id'', e.id, ''provider'', e.provider, ''ticker'', e.ticker,
                ''title'', e.title, ''event_type'', e.event_type, ''published_at'', e.published_at) end,
            ''market_snapshot'', case when m.id is not null then jsonb_build_object(''id'', m.id, ''price'', m.price, ''volume'', m.volume,
                ''relative_volume'', m.relative_volume, ''captured_at'', m.captured_at) end)
        from page p join public.signals s on s.id = p.id
        left join public.news_events e on e.id = s.news_event_id
        left join public.market_snapshots m on m.id = s.market_snapshot_id
        left join public.orders t on t.signal_id = s.id and t.purpose = ''entry''
        left join public.trade_skips k on k.signal_id = s.id
        left join public.signal_outcomes o on o.signal_id = s.id
        order by p.created_at desc, p.id'
        using least(greatest(row_limit, 1), 100), ticker_filter, from_day, to_day, direction_filter, min_score,
              after_time, after_id, greatest(row_offset, 0);
end $$;
revoke execute on function public.signal_feed(integer, text, date, date, text, double precision, timestamptz, uuid, integer)
    from public, anon, authenticated;
grant execute on function public.signal_feed(integer, text, date, date, text, double precision, timestamptz, uuid, integer) to service_role;
