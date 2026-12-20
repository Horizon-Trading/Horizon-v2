-- Buying 10 at $100 and selling at $102 with $1 per side nets $18, once.
begin;
do $$
declare
    t0 constant timestamptz := now();
    event uuid; signal uuid; entry uuid; closing uuid; p public.positions;
begin
    for fee in 0..1 loop
        insert into public.news_events (provider, provider_event_id, ticker, title, url, published_at)
        values ('test', 'cost-' || fee, 'COST', 'T', 'u', now()) returning id into event;
        insert into public.signals (news_event_id, ticker) values (event, 'COST') returning id into signal;
        -- First pass: the exit fee is unknown. Second pass: both are modeled.
        insert into public.orders (signal_id, client_order_id, ticker, purpose, side, quantity, reason, fee, fee_source)
        values (signal, 'cost-in-' || fee, 'COST', 'entry', 'buy', 10, 'test', 1, 'modeled') returning id into entry;
        insert into public.orders (signal_id, entry_order_id, client_order_id, ticker, purpose, side, quantity, reason, fee, fee_source)
        values (signal, entry, 'cost-out-' || fee, 'COST', 'exit', 'sell', 10, 'test',
                case fee when 1 then 1 end, case fee when 1 then 'modeled' end) returning id into closing;
        perform public.apply_paper_order_state(entry, 'ci' || fee, 'filled', 10, 100, t0);
        select * into p from public.positions where entry_order_id = entry;
        if (p.fees, p.fees_known) is distinct from (1::numeric, true) then
            raise exception 'an unfilled exit must not be charged: %', p;
        end if;
        for replay in 1..3 loop
            perform public.apply_paper_order_state(closing, 'co' || fee, 'filled', 10, 102, t0);
        end loop;
        select * into p from public.positions where entry_order_id = entry;
        if fee = 1 and (p.realized_pnl, p.fees, p.net_pnl, p.fees_known) is distinct from (20::numeric, 2::numeric, 18::numeric, true) then
            raise exception 'expected $20 gross and $18 net: %', p;
        elsif fee = 0 and p.fees_known then
            raise exception 'an unknown fee must be disclosed: %', p;
        end if;
    end loop;
    -- Starting with $1,000, both trades return $20 and three assumed fees apply.
    if 1000 + (select sum(amount) from public.order_cash_movements where ticker = 'COST')
       - (select sum(amount) from public.modeled_fees_daily) <> 1037 then
        raise exception 'cash does not reconcile';
    end if;
    begin
        update public.orders set fee_source = null where id = entry;
        raise exception 'fee without a source was allowed' using errcode = 'assert_failure';
    exception when check_violation then null;
    end;
end $$;
rollback;
