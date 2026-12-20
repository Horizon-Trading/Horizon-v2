-- Repeatable synthetic sample: one article affecting two fictional tickers, one
-- closed paper trade, one skipped signal and a duplicate delivery.
--
-- Safe to run repeatedly against a local or disposable database: IDs and times
-- are fixed and nothing is deleted. Needs no provider credentials. The provider is
-- 'sample', so workers never retry, rescore or trade these records.
--
-- Prices are invented. Features, scores and simulations were calculated from them
-- by the real worker code and engine.
\set ON_ERROR_STOP on
begin;

create temporary table sample_input on commit drop as select $sample$
{
  "article": {
    "provider": "sample",
    "provider_article_id": "sample-article-1",
    "title": "Example Robotics and Example Components announce supply partnership",
    "url": "https://example.com/sample/supply-partnership",
    "summary": "Example Robotics will buy motion parts from Example Components under a three-year agreement. Both companies are fictional.",
    "event_type": "partnership",
    "source": "Horizon sample",
    "author": null,
    "symbols": [
      "XMPLA",
      "XMPLB"
    ],
    "published_at": "2026-10-05T14:30:00+00:00",
    "received_at": "2026-10-05T14:30:04+00:00"
  },
  "signals": [
    {
      "id": "5a3b1e00-0004-4000-8000-000000000011",
      "news_event_id": "5a3b1e00-0002-4000-8000-000000000011",
      "market_snapshot_id": "5a3b1e00-0003-4000-8000-000000000011",
      "ticker": "XMPLA",
      "score": 71.08,
      "confidence": 0.333333,
      "expected_return": 0.020727,
      "probability_profit": 0.776,
      "model_version": "normal-log-returns-v1",
      "analysis": {
        "event_type": "partnership",
        "score_kind": "20pct_news_attention_80pct_model_probability",
        "confidence_kind": "history_count_divided_by_60",
        "model": {
          "mean_daily_log_return": 0.004002,
          "daily_volatility": 0.011762,
          "annualized_volatility": 0.186717,
          "expected_return": 0.020727,
          "probability_profit": 0.776,
          "p05": -0.022829,
          "median": 0.020355,
          "p95": 0.065013,
          "histogram_edges": [-0.080847, -0.069835, -0.058822, -0.047809, -0.036796, -0.025784, -0.014771, -0.003758, 0.007255, 0.018267, 0.02928, 0.040293, 0.051306, 0.062318, 0.073331, 0.084344, 0.095357, 0.10637, 0.117382, 0.128395, 0.139408],
          "histogram_counts": [4, 8, 30, 103, 244, 511, 917, 1318, 1552, 1597, 1389, 1040, 662, 362, 151, 76, 26, 7, 1, 2],
          "rolling_5_session_volatility": [0.220696, 0.187254, 0.107134, 0.104803, 0.138874, 0.143878, 0.163701, 0.159761, 0.103655, 0.101348, 0.154581, 0.154282, 0.151892, 0.265828, 0.263104, 0.190094],
          "paths": 10000,
          "horizon_days": 5,
          "seed": 42,
          "observations": 20,
          "assumptions": "IID normal daily log returns fitted to prior completed sessions. Historical drift is noisy; no news causality, fees or slippage modeled. Model probabilities are not calibrated forecasts."
        },
        "direction": "long"
      },
      "created_at": "2026-10-05T14:30:07+00:00",
      "updated_at": "2026-10-05T14:30:07+00:00",
      "news_event": {
        "id": "5a3b1e00-0002-4000-8000-000000000011",
        "provider": "sample",
        "provider_event_id": "sample-article-1",
        "ticker": "XMPLA",
        "title": "Example Robotics and Example Components announce supply partnership",
        "url": "https://example.com/sample/supply-partnership",
        "summary": "Example Robotics will buy motion parts from Example Components under a three-year agreement. Both companies are fictional.",
        "event_type": "partnership",
        "source": "Horizon sample",
        "author": null,
        "published_at": "2026-10-05T14:30:00+00:00",
        "received_at": "2026-10-05T14:30:04+00:00"
      },
      "market_snapshot": {
        "id": "5a3b1e00-0003-4000-8000-000000000011",
        "news_event_id": "5a3b1e00-0002-4000-8000-000000000011",
        "ticker": "XMPLA",
        "price": 100.0,
        "volume": 412000,
        "market_cap": null,
        "float_shares": null,
        "captured_at": "2026-10-05T14:30:06+00:00",
        "available_at": "2026-10-05T14:30:06.4+00:00",
        "price_observed_at": "2026-10-05T14:30:05+00:00",
        "price_change": 0.002121,
        "market_adjusted_return": 0.002801,
        "relative_volume": 1.316473,
        "volatility": 0.186717,
        "feature_data": {
          "status": "complete",
          "feed": "synthetic",
          "adjustment": "split",
          "benchmark": "synthetic index",
          "window": 20,
          "as_of": "2026-10-02",
          "bars": [
            {"date": "2026-09-03", "close": 91.57, "volume": 731450},
            {"date": "2026-09-04", "close": 93.36, "volume": 963635},
            {"date": "2026-09-08", "close": 95.37, "volume": 1142617},
            {"date": "2026-09-09", "close": 95.81, "volume": 891541},
            {"date": "2026-09-10", "close": 95.3, "volume": 817469},
            {"date": "2026-09-11", "close": 94.43, "volume": 909952},
            {"date": "2026-09-14", "close": 94.83, "volume": 733068},
            {"date": "2026-09-15", "close": 94.04, "volume": 819761},
            {"date": "2026-09-16", "close": 92.79, "volume": 917049},
            {"date": "2026-09-17", "close": 93.37, "volume": 943115},
            {"date": "2026-09-18", "close": 93.88, "volume": 824888},
            {"date": "2026-09-21", "close": 94.86, "volume": 823889},
            {"date": "2026-09-22", "close": 94.19, "volume": 818451},
            {"date": "2026-09-23", "close": 94.56, "volume": 926821},
            {"date": "2026-09-24", "close": 94.85, "volume": 850401},
            {"date": "2026-09-25", "close": 93.52, "volume": 729670},
            {"date": "2026-09-28", "close": 94.49, "volume": 1096910},
            {"date": "2026-09-29", "close": 95.22, "volume": 970404},
            {"date": "2026-09-30", "close": 98.37, "volume": 1009032},
            {"date": "2026-10-01", "close": 98.99, "volume": 803657},
            {"date": "2026-10-02", "close": 99.2, "volume": 1166644}
          ],
          "benchmark_bars": [
            {"date": "2026-09-03", "close": 496.02, "volume": 5678528},
            {"date": "2026-09-04", "close": 496.67, "volume": 4160078},
            {"date": "2026-09-08", "close": 500.79, "volume": 5895575},
            {"date": "2026-09-09", "close": 498.37, "volume": 5477748},
            {"date": "2026-09-10", "close": 501.72, "volume": 4753169},
            {"date": "2026-09-11", "close": 501.32, "volume": 4077529},
            {"date": "2026-09-14", "close": 500.91, "volume": 6163818},
            {"date": "2026-09-15", "close": 507.03, "volume": 5181872},
            {"date": "2026-09-16", "close": 507.9, "volume": 5797059},
            {"date": "2026-09-17", "close": 508.15, "volume": 6197032},
            {"date": "2026-09-18", "close": 510.76, "volume": 5785323},
            {"date": "2026-09-21", "close": 514.61, "volume": 6302746},
            {"date": "2026-09-22", "close": 514.9, "volume": 4987408},
            {"date": "2026-09-23", "close": 517.11, "volume": 6002271},
            {"date": "2026-09-24", "close": 514.48, "volume": 5111552},
            {"date": "2026-09-25", "close": 513.74, "volume": 6338966},
            {"date": "2026-09-28", "close": 512.78, "volume": 6197166},
            {"date": "2026-09-29", "close": 509.08, "volume": 4243635},
            {"date": "2026-09-30", "close": 504.87, "volume": 4339922},
            {"date": "2026-10-01", "close": 500.34, "volume": 4542467},
            {"date": "2026-10-02", "close": 500.0, "volume": 6413700}
          ],
          "daily_log_returns": [0.019359, 0.021301, 0.004603, -0.005337, -0.009171, 0.004227, -0.008366, -0.013381, 0.006231, 0.005447, 0.010385, -0.007088, 0.003921, 0.003062, -0.014121, 0.010319, 0.007696, 0.032546, 0.006283, 0.002119],
          "definitions": "Prior completed NY sessions; close-to-close return; latest full-session volume / prior 20-session mean; stock minus SPY return; sample log-return volatility annualized by sqrt(252)."
        }
      }
    },
    {
      "id": "5a3b1e00-0004-4000-8000-000000000012",
      "news_event_id": "5a3b1e00-0002-4000-8000-000000000012",
      "market_snapshot_id": "5a3b1e00-0003-4000-8000-000000000012",
      "ticker": "XMPLB",
      "score": 45.0,
      "confidence": 0.333333,
      "expected_return": -0.004097,
      "probability_profit": 0.45,
      "model_version": "normal-log-returns-v1",
      "analysis": {
        "event_type": "partnership",
        "score_kind": "20pct_news_attention_80pct_model_probability",
        "confidence_kind": "history_count_divided_by_60",
        "model": {
          "mean_daily_log_return": -0.001006,
          "daily_volatility": 0.016674,
          "annualized_volatility": 0.264691,
          "expected_return": -0.004097,
          "probability_profit": 0.45,
          "p05": -0.063992,
          "median": -0.004817,
          "p95": 0.057489,
          "histogram_edges": [-0.141786, -0.126512, -0.111237, -0.095962, -0.080687, -0.065412, -0.050137, -0.034862, -0.019587, -0.004312, 0.010963, 0.026238, 0.041513, 0.056788, 0.072063, 0.087338, 0.102613, 0.117888, 0.133163, 0.148438, 0.163713],
          "histogram_counts": [4, 8, 38, 122, 290, 569, 1043, 1387, 1587, 1570, 1344, 916, 597, 299, 133, 65, 19, 6, 1, 2],
          "rolling_5_session_volatility": [0.263397, 0.212673, 0.205441, 0.203387, 0.205341, 0.088229, 0.063034, 0.072182, 0.075529, 0.127308, 0.117295, 0.325448, 0.39578, 0.394154, 0.374398, 0.390284],
          "paths": 10000,
          "horizon_days": 5,
          "seed": 42,
          "observations": 20,
          "assumptions": "IID normal daily log returns fitted to prior completed sessions. Historical drift is noisy; no news causality, fees or slippage modeled. Model probabilities are not calibrated forecasts."
        },
        "direction": "watch"
      },
      "created_at": "2026-10-05T14:30:07+00:00",
      "updated_at": "2026-10-05T14:30:07+00:00",
      "news_event": {
        "id": "5a3b1e00-0002-4000-8000-000000000012",
        "provider": "sample",
        "provider_event_id": "sample-article-1",
        "ticker": "XMPLB",
        "title": "Example Robotics and Example Components announce supply partnership",
        "url": "https://example.com/sample/supply-partnership",
        "summary": "Example Robotics will buy motion parts from Example Components under a three-year agreement. Both companies are fictional.",
        "event_type": "partnership",
        "source": "Horizon sample",
        "author": null,
        "published_at": "2026-10-05T14:30:00+00:00",
        "received_at": "2026-10-05T14:30:04+00:00"
      },
      "market_snapshot": {
        "id": "5a3b1e00-0003-4000-8000-000000000012",
        "news_event_id": "5a3b1e00-0002-4000-8000-000000000012",
        "ticker": "XMPLB",
        "price": 40.0,
        "volume": 96000,
        "market_cap": null,
        "float_shares": null,
        "captured_at": "2026-10-05T14:30:06+00:00",
        "available_at": "2026-10-05T14:30:06.4+00:00",
        "price_observed_at": "2026-10-05T14:30:05+00:00",
        "price_change": 0.007742,
        "market_adjusted_return": 0.008422,
        "relative_volume": 1.135372,
        "volatility": 0.264691,
        "feature_data": {
          "status": "complete",
          "feed": "synthetic",
          "adjustment": "split",
          "benchmark": "synthetic index",
          "window": 20,
          "as_of": "2026-10-02",
          "bars": [
            {"date": "2026-09-03", "close": 41.17, "volume": 327184},
            {"date": "2026-09-04", "close": 42.79, "volume": 325488},
            {"date": "2026-09-08", "close": 42.52, "volume": 412978},
            {"date": "2026-09-09", "close": 42.93, "volume": 383693},
            {"date": "2026-09-10", "close": 43.18, "volume": 396002},
            {"date": "2026-09-11", "close": 43.88, "volume": 498357},
            {"date": "2026-09-14", "close": 43.12, "volume": 425150},
            {"date": "2026-09-15", "close": 43.01, "volume": 432102},
            {"date": "2026-09-16", "close": 42.68, "volume": 367224},
            {"date": "2026-09-17", "close": 42.15, "volume": 324771},
            {"date": "2026-09-18", "close": 41.77, "volume": 385028},
            {"date": "2026-09-21", "close": 41.6, "volume": 347339},
            {"date": "2026-09-22", "close": 41.57, "volume": 422044},
            {"date": "2026-09-23", "close": 41.16, "volume": 519736},
            {"date": "2026-09-24", "close": 41.57, "volume": 454895},
            {"date": "2026-09-25", "close": 41.37, "volume": 356368},
            {"date": "2026-09-28", "close": 39.58, "volume": 498714},
            {"date": "2026-09-29", "close": 40.44, "volume": 479351},
            {"date": "2026-09-30", "close": 40.35, "volume": 466880},
            {"date": "2026-10-01", "close": 40.04, "volume": 501318},
            {"date": "2026-10-02", "close": 40.35, "volume": 472577}
          ],
          "benchmark_bars": [
            {"date": "2026-09-03", "close": 496.02, "volume": 5678528},
            {"date": "2026-09-04", "close": 496.67, "volume": 4160078},
            {"date": "2026-09-08", "close": 500.79, "volume": 5895575},
            {"date": "2026-09-09", "close": 498.37, "volume": 5477748},
            {"date": "2026-09-10", "close": 501.72, "volume": 4753169},
            {"date": "2026-09-11", "close": 501.32, "volume": 4077529},
            {"date": "2026-09-14", "close": 500.91, "volume": 6163818},
            {"date": "2026-09-15", "close": 507.03, "volume": 5181872},
            {"date": "2026-09-16", "close": 507.9, "volume": 5797059},
            {"date": "2026-09-17", "close": 508.15, "volume": 6197032},
            {"date": "2026-09-18", "close": 510.76, "volume": 5785323},
            {"date": "2026-09-21", "close": 514.61, "volume": 6302746},
            {"date": "2026-09-22", "close": 514.9, "volume": 4987408},
            {"date": "2026-09-23", "close": 517.11, "volume": 6002271},
            {"date": "2026-09-24", "close": 514.48, "volume": 5111552},
            {"date": "2026-09-25", "close": 513.74, "volume": 6338966},
            {"date": "2026-09-28", "close": 512.78, "volume": 6197166},
            {"date": "2026-09-29", "close": 509.08, "volume": 4243635},
            {"date": "2026-09-30", "close": 504.87, "volume": 4339922},
            {"date": "2026-10-01", "close": 500.34, "volume": 4542467},
            {"date": "2026-10-02", "close": 500.0, "volume": 6413700}
          ],
          "daily_log_returns": [0.038595, -0.00633, 0.009596, 0.005807, 0.016081, -0.017472, -0.002554, -0.007702, -0.012496, -0.009056, -0.004078, -0.000721, -0.009912, 0.009912, -0.004823, -0.044232, 0.021495, -0.002228, -0.007712, 0.007712],
          "definitions": "Prior completed NY sessions; close-to-close return; latest full-session volume / prior 20-session mean; stock minus SPY return; sample log-return volatility annualized by sqrt(252)."
        }
      }
    }
  ],
  "orders": [
    {
      "id": "5a3b1e00-0005-4000-8000-000000000011",
      "signal_id": "5a3b1e00-0004-4000-8000-000000000011",
      "entry_order_id": null,
      "client_order_id": "sample-entry-1",
      "broker_order_id": "sample-broker-entry-1",
      "ticker": "XMPLA",
      "purpose": "entry",
      "side": "buy",
      "quantity": 10,
      "limit_price": 101.0,
      "status": "filled",
      "filled_quantity": 10,
      "filled_avg_price": 100.0,
      "fee": 1.0,
      "fee_source": "modeled",
      "reason": "qualifying_signal",
      "created_at": "2026-10-05T14:31:00+00:00",
      "broker_updated_at": "2026-10-05T14:31:02+00:00"
    },
    {
      "id": "5a3b1e00-0005-4000-8000-000000000012",
      "signal_id": "5a3b1e00-0004-4000-8000-000000000011",
      "entry_order_id": "5a3b1e00-0005-4000-8000-000000000011",
      "client_order_id": "sample-exit-1",
      "broker_order_id": "sample-broker-exit-1",
      "ticker": "XMPLA",
      "purpose": "exit",
      "side": "sell",
      "quantity": 10,
      "limit_price": null,
      "status": "filled",
      "filled_quantity": 10,
      "filled_avg_price": 102.0,
      "fee": 1.0,
      "fee_source": "modeled",
      "reason": "max_holding_period",
      "created_at": "2026-10-12T13:31:00+00:00",
      "broker_updated_at": "2026-10-12T13:31:02+00:00"
    }
  ],
  "trade": {
    "entry_order_id": "5a3b1e00-0005-4000-8000-000000000011",
    "ticker": "XMPLA",
    "quantity": 0,
    "avg_entry_price": 100.0,
    "realized_pnl": 20.0,
    "fees": 2.0,
    "fees_known": true,
    "net_pnl": 18.0,
    "opened_at": "2026-10-05T14:31:02+00:00",
    "closed_at": "2026-10-12T13:31:02+00:00"
  }
}$sample$::jsonb as data;

-- Deliver the article twice, using the same upserts as the news worker.
do $$
begin
    for delivery in 1..2 loop
        insert into public.news_articles
            (provider, provider_article_id, title, url, summary, event_type, source, symbols, published_at, received_at)
        select a->>'provider', a->>'provider_article_id', a->>'title', a->>'url', a->>'summary', a->>'event_type',
               a->>'source', array(select jsonb_array_elements_text(a->'symbols')),
               (a->>'published_at')::timestamptz, (a->>'received_at')::timestamptz
        from (select data->'article' as a from sample_input) article
        on conflict (provider, provider_article_id) do update set
            title = excluded.title, url = excluded.url, summary = excluded.summary, event_type = excluded.event_type,
            source = excluded.source, symbols = excluded.symbols, published_at = excluded.published_at;

        insert into public.news_events
            (id, provider, provider_event_id, ticker, title, url, summary, event_type, source,
             published_at, received_at, created_at, article_id)
        select e.id, e.provider, e.provider_event_id, e.ticker, e.title, e.url, e.summary, e.event_type, e.source,
               e.published_at, e.received_at, e.received_at, article.id
        from sample_input, jsonb_array_elements(data->'signals') as s,
             jsonb_populate_record(null::public.news_events, s->'news_event') as e
        join public.news_articles article
          on article.provider = e.provider and article.provider_article_id = e.provider_event_id
        on conflict (provider, provider_event_id, ticker) do update set
            title = excluded.title, url = excluded.url, summary = excluded.summary, event_type = excluded.event_type,
            source = excluded.source, published_at = excluded.published_at, article_id = excluded.article_id;
    end loop;
end $$;

insert into public.market_snapshots
    (id, news_event_id, ticker, price, volume, relative_volume, captured_at, available_at, price_observed_at,
     price_change, market_adjusted_return, volatility, feature_data)
select m.id, m.news_event_id, m.ticker, m.price, m.volume, m.relative_volume, m.captured_at, m.available_at, m.price_observed_at,
       m.price_change, m.market_adjusted_return, m.volatility, m.feature_data
from sample_input, jsonb_array_elements(data->'signals') as s,
     jsonb_populate_record(null::public.market_snapshots, s->'market_snapshot') as m
on conflict (news_event_id) do nothing;

-- The second signal's direction is "watch", so it never becomes an order.
insert into public.signals
    (id, news_event_id, market_snapshot_id, ticker, score, confidence, expected_return, probability_profit,
     model_version, analysis, created_at, updated_at)
select r.id, r.news_event_id, r.market_snapshot_id, r.ticker, r.score, r.confidence, r.expected_return,
       r.probability_profit, r.model_version, r.analysis, r.created_at, r.updated_at
from sample_input, jsonb_array_elements(data->'signals') as s,
     jsonb_populate_record(null::public.signals, s) as r
on conflict (news_event_id) do nothing;

insert into public.orders
    (id, signal_id, entry_order_id, client_order_id, ticker, purpose, side, quantity, limit_price, fee, fee_source, reason,
     created_at)
select o.id, o.signal_id, o.entry_order_id, o.client_order_id, o.ticker, o.purpose, o.side, o.quantity,
       o.limit_price, o.fee, o.fee_source, o.reason, o.created_at
from sample_input, jsonb_array_elements(data->'orders') as item,
     jsonb_populate_record(null::public.orders, item) as o
order by o.created_at
on conflict (client_order_id) do nothing;

-- Fills go through the real reconciliation function, entry first.
do $$
declare o record;
begin
    for o in
        select f.* from sample_input, jsonb_array_elements(data->'orders') as item,
             jsonb_populate_record(null::public.orders, item) as f
        order by f.created_at
    loop
        perform public.apply_paper_order_state(
            o.id, o.broker_order_id, o.status, o.filled_quantity, o.filled_avg_price, o.broker_updated_at);
    end loop;
end $$;

-- Reconciliation stamps the close with the current time; use the sample's time.
update public.positions p set closed_at = (data->'trade'->>'closed_at')::timestamptz
from sample_input
where p.entry_order_id = (data->'trade'->>'entry_order_id')::uuid
  and p.closed_at is distinct from (data->'trade'->>'closed_at')::timestamptz;

commit;
