-- Filters, and paging over equal times without repeats or omissions.
begin;
insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at)
select 'test', 'feed-' || g, case when g % 5 = 0 then 'FEEDB' else 'FEEDA' end, 'Headline ' || g, 'u', now() from generate_series(1, 60) g;
-- Three times shared by twenty signals each, late on 2 March 2030 in New York.
insert into public.signals (news_event_id, ticker, score, created_at, analysis)
select id, ticker, n, '2030-03-03T04:00:00Z'::timestamptz + (n % 3) * interval '1 second',
       jsonb_build_object('direction', case when n % 2 = 0 then 'long' else 'watch' end)
from (select id, ticker, split_part(provider_event_id, '-', 2)::int as n from public.news_events where provider = 'test') e;

do $$
declare
    page jsonb[]; seen uuid[]; last jsonb; pages int; wanted uuid[]; direction text;
begin
    foreach direction in array array[null, 'long'] loop
        seen := '{}'; last := null; pages := 0;
        loop
            select array_agg(row) into page from public.signal_feed(7, 'FEEDA', '2030-03-02', '2030-03-02', direction, 5,
                (last->>'created_at')::timestamptz, (last->>'id')::uuid) row;
            exit when page is null;
            seen := seen || array(select (row->>'id')::uuid from unnest(page) with ordinality as t(row, position) order by position);
            last := page[array_length(page, 1)];
            pages := pages + 1;
        end loop;
        select array_agg(id order by created_at desc, id) into wanted from public.signals
        where ticker = 'FEEDA' and score >= 5 and (direction is null or analysis->>'direction' = direction);
        if pages < 3 or seen is distinct from wanted then
            raise exception 'direction % pages % found % of %', direction, pages, array_length(seen, 1), array_length(wanted, 1);
        end if;
    end loop;
    if exists (select 1 from public.signal_feed(100, 'FEEDA', '2030-03-03', '2030-03-03')) then
        raise exception 'days must be New York days';
    end if;
    if (select count(*) from public.signal_feed(100000)) > 100 then raise exception 'pages must stay bounded'; end if;
    if exists (select 1 from public.signal_feed(10, 'FEEDA''; drop table signals; --')) then raise exception 'filter text must be a value'; end if;
end $$;

-- Several tickers at once keep the same order; an unknown one changes nothing.
do $$ begin
    if array(select (row->>'id')::uuid from public.signal_feed(100, null, '2030-03-02', '2030-03-02', ticker_list => array['FEEDA', 'FEEDB', 'NONE']) row)
       is distinct from array(select id from public.signals where ticker in ('FEEDA', 'FEEDB') order by created_at desc, id)
       or (select count(*) from public.signal_feed(100, null, '2030-03-02', '2030-03-02', ticker_list => array['FEEDB'])) <> 12
       or exists (select 1 from public.signal_feed(100, ticker_list => '{}')) then
        raise exception 'the ticker list is not applied';
    end if;
end $$;

-- What happened to the signal.
do $$
declare target uuid; found jsonb;
begin
    select id into target from public.signals where ticker = 'FEEDB' and score = 60;
    select row into found from public.signal_feed(1, 'FEEDB', null, null, null, 60) row;
    if found->>'trade_state' <> 'not_evaluated' or found->'outcome' <> 'null' or found->'news_event'->>'title' <> 'Headline 60' then
        raise exception 'new signal: %', found;
    end if;
    insert into public.trade_skips (signal_id, reason) values (target, 'score_too_low');
    insert into public.signal_outcomes (signal_id, strategy_version, available_at, next_check_at) values (target, 'v', now(), now());
    select row into found from public.signal_feed(1, 'FEEDB', null, null, null, 60) row;
    if found->>'trade_state' <> 'skipped' or found->'outcome'->>'status' <> 'pending' then raise exception 'skipped signal: %', found; end if;
    insert into public.orders (signal_id, client_order_id, ticker, purpose, side, quantity, filled_quantity, filled_avg_price, reason)
    values (target, 'feed-order', 'FEEDB', 'entry', 'buy', 2, 1, 10, 'test');
    select row into found from public.signal_feed(1, 'FEEDB', null, null, null, 60) row;
    if found->>'trade_state' <> 'traded' then raise exception 'traded signal: %', found; end if;
end $$;
set local role service_role;
select count(*) from public.signal_feed(5);
rollback;
