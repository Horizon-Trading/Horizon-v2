# Signal trace

One signal, followed from the news feed to the screen. Evidence for roadmap
task H01, checked against commit `c2c8e26`. Task statuses are in
[horizon-2-roadmap.md](horizon-2-roadmap.md).

## Path

| Step | Code | Stored in |
| --- | --- | --- |
| 1. Receive article | `workers/news/stream.py` `stream_news()`, consumed by `workers/core/run.py` `main()` | |
| 2. Normalize, one event per ticker | `workers/news/process.py` `process_news()`, `normalize_article()`, `article_record()`; category and summary from `workers/news/analysis.py` | |
| 3. Persist article and events | `workers/news/repository.py` `save_article()`, `save_events()` | `news_articles`, `news_events` |
| 4. Capture price and features | `process.py` `capture_snapshot()`; `workers/market_data/market_data.py` `get_market_snapshot()`; `workers/market_data/features.py` `get_features()`; `workers/market_data/repository.py` `save_snapshot()` | `market_snapshots` |
| 5. Score | `workers/signals/scoring.py` `score_signal()`; `workers/signals/native.py` `run_quant()` runs `engine/src/main.cpp`, which calls `horizon::simulate` | |
| 6. Persist signal | `workers/signals/repository.py` `save_signal()`; superseded revisions kept by trigger `record_signal_history` | `signals`, `signal_history` |
| 7. Qualify and reserve order | `workers/trader/trader.py` `trading_cycle()`; `workers/trader/decisions.py` `qualifies()`, `order_quantity()`; `workers/trader/repository.py` `reserve_order()` | `orders` |
| 8. Submit and reconcile fills | `workers/trader/reconcile.py` `send_reserved_order()`, `reconcile_orders()`; `workers/trader/broker.py`; SQL function `apply_paper_order_state` | `orders`, `executions`, `positions` |
| 9. Capture account | `workers/trader/portfolio.py` `capture_portfolio()`, `refresh_history()` | `portfolio_snapshots`, `portfolio_history` |
| 10. Serve | `apps/api/src/routes/{news,signals,portfolio}.py`; field lists in `apps/api/src/domain.py`; `apps/api/src/cache.py` | |
| 11. Proxy | `apps/web/proxy.ts` (Basic auth), `apps/web/app/api/[...path]/route.ts` (adds the API token) | |
| 12. Display | `apps/web/app/page.tsx`, `apps/web/app/signals/[id]/page.tsx`, `apps/web/app/portfolio/page.tsx` | |

Retries run beside this path: `recover_snapshots()` in `process.py` and
`recover_features()` in `workers/core/recovery.py`, scheduled by `run.py`.
`workers/core/reanalyze.py` rescores stored events on demand.

## Identity and links

- Article: `(provider, provider_article_id)`. Event: `(provider,
  provider_event_id, ticker)`, linked by `news_events.article_id`.
- One snapshot and one signal per event (unique `news_event_id`). A composite
  foreign key makes the signal's snapshot match its event and ticker.
- One entry order per signal, with client ID `hzn-entry-<signal id>`. Exit orders
  and the position reference the entry order.

## API responses

| Route | Screen |
| --- | --- |
| `GET /signals`, `GET /news`, `GET /ready` | Dashboard |
| `GET /signals/{id}`, `GET /signals/{id}/history` | Signal detail |
| `GET /portfolio`, `/portfolio/orders`, `/portfolio/trades` | Portfolio |
| `GET /status` | None (proxied, but no screen reads it) |
| `GET /health` | None (liveness probe) |

## Baseline

Run on macOS (Apple silicon) in a clean clone with dummy settings and no
provider access. PostgreSQL 18 was a disposable cluster.

| Check | Command | Result |
| --- | --- | --- |
| Engine | `ctest --test-dir build/engine -C Release --output-on-failure` | 1 of 1 passed |
| Workers | `cd workers && uv run python -m unittest discover -s tests` | 131 passed |
| API | `cd apps/api && uv run python -m unittest discover -s tests` | 26 passed |
| Web unit | `cd apps/web && node --experimental-strip-types --test tests/*.test.mjs` | 15 passed |
| Web types | `cd apps/web && npx tsc --noEmit` | Passed |
| Web lint | `cd apps/web && npm run lint` | Passed |
| Web build | `cd apps/web && npm run build -- --webpack` | Passed |
| Migrations and seed | each file in `supabase/migrations`, then `supabase/seed.sql` | 33 applied, seed loaded |
| SQL suites | each file in `supabase/tests` | 12 of 12 passed |

Without a root `.env`, 3 worker and 6 API tests error because `Settings` requires
`SUPABASE_URL` and `SUPABASE_SECRET_KEY` (workers also need the two Alpaca keys).
Any dummy values work. There is no CI workflow.

Not covered: Docker builds, a live Alpaca session, browser checks, or a real
paper entry, fill and exit.

## Gaps found

Reproduced:

1. **A late replay reverts event text.** `news_articles` rejects a revision older
   than the stored one; `news_events` has no such check. Replaying the original
   after a revision left the article "Revised" and the event "Original". (H07)
2. **A corrected headline can change a score.** Changing a headline to a merger
   story moved the baseline score from 30 to 65. A processed event is not rescored
   on delivery, but feature recovery and `reanalyze` score the current event row,
   not the text seen at decision time. (H10, H11)
3. **The proxy hides stale data.** The API sets `X-Data-Stale` when it serves
   a cached response, up to 10 minutes old, during a database failure. `route.ts`
   returns only `Content-Type` and `Cache-Control`, so the dashboard labels that
   data current. `X-Next-Cursor` is dropped too. (H09, H20, H21)
4. **Realized P&L includes open positions.** `portfolio_trade_stats()` counts
   partial exits, so it can report $20 realized with zero closed trades. The total
   is valid but does not match the closed trade list. (H15)
5. **The seed runs once.** A second run fails on a duplicate key. (H02)

From reading the code:

6. A signal the trader passes over leaves no record: `qualifies()` returns only
   true or false, and the later checks just `continue`. (H12, H16)
7. The `news_stream` status is written on connect and disconnect only, so a silent
   connection looks the same as a quiet market. (H09)
8. No outcome is measured after a signal, so nothing shows whether scores are
   useful. (H16)
9. `received_at` is the database insert time, not the time the worker received
   the article. (H06)
10. `README.md` publishes a shared dashboard login, which opens real provider
    news and account data, not a synthetic sample. (H03, H04, H05)
