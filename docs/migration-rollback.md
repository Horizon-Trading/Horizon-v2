# Rollback procedures

No rollback step deletes historical data. Choose the smallest rollback
that addresses the problem.

## 1. Configuration rollback (no deploy)

Most behaviour changes are settings. Restoring the old cadence, if a new
interval turns out to be wrong:

| Behaviour | Setting | Old value |
| --- | --- | --- |
| Idle recovery cadence | `RECOVERY_INTERVAL_SECONDS` | 30 |
| Heartbeat writes | `HEARTBEAT_INTERVAL_SECONDS` | 30 (minimum allowed) |
| Portfolio snapshots | `PORTFOLIO_OPEN_INTERVAL_SECONDS` / `PORTFOLIO_CLOSED_INTERVAL_SECONDS` | 60 / 300 (minimums) |
| API response cache | `API_CACHE_SECONDS` | 0 |
| Dashboard polling | `NEXT_PUBLIC_POLL_INTERVAL_SECONDS` | 30 (rebuild web) |
| Feature recovery, portfolio capture/history | `*_ENABLED` | true |

## 2. Code rollback (keep the new schema)

Old code (commit `9d69efb`) runs against the new schema once two triggers
are changed back:

1. Stop the workers.
2. Apply `supabase/rollback/performance_code_rollback.sql` as a new
   migration (`npx supabase migration new rollback_performance_triggers`,
   paste the file, `npx supabase db push --linked`). It removes the
   skip-unchanged triggers (old code expects every upsert to return a row)
   and restores insert-time signal history.
3. Deploy the old API, web and worker code; start the workers.

What remains and why it is safe:

- New tables (`news_articles`, `portfolio_history`,
  `portfolio_trade_totals`) keep their data; old code does not read them.
- Event payloads released by the backfill stay on `news_articles`; the old
  code never reads `news_events.raw_data` (the API strips it, reanalysis
  uses title and summary). If a consumer needs per-event copies again:

  ```sql
  -- repeat until 0 rows; restores identical copies from the article
  update public.news_events n set raw_data = a.raw_data
  from public.news_articles a
  where n.id in (select n2.id from public.news_events n2
                 where n2.raw_data is null and n2.article_id is not null limit 2000)
    and a.id = n.article_id;
  ```

  This re-duplicates payloads and costs I/O; run it in batches off-peak.
- Recovery RPCs keep their signatures; their pending flags are maintained
  by triggers, so they stay correct with old worker code.
- The old portfolio page reads history from the newest snapshot; old
  workers write it again on their next capture.

Tested locally on the upgraded benchmark database
(`docs/database-performance.md`, section 84).

## 3. Rolling forward again

Migrations already recorded as applied do not run twice. To re-enable the
skip-unchanged triggers and revision-only history after a code rollback,
create a new migration with the bodies of
`20261122000400_skip_unchanged_writes.sql` (triggers only; the function
still exists) and `20261122000500_signal_history_revisions.sql`, then
deploy the new code as in `docs/migration-runbook.md`.

## 4. Full schema rollback

Not provided. Dropping the new tables or columns would delete articles,
portfolio history and recovery bookkeeping that the rest of the system now
relies on, which this project does not do. If a specific migration causes
a problem, write a targeted forward migration (for example, drop one index
or restore one function definition) and test it with the upgrade procedure
in `docs/database-performance.md`, section 82.

## 5. Restore from backup (last resort)

Only for data corruption, and only with the project owner's explicit
authorization: Supabase point-in-time recovery to a time before the
migration window. Everything written after that point (news, orders,
fills) is lost and must be reconciled against the broker.

## 6. Data collection changes (`20261219000100` to `20261220000100`)

These add columns, tables, triggers and one index. They rewrite no existing rows:
old snapshots, events and signals keep empty values for what was never recorded.

Deploy in this order: stop the workers, apply the migrations, deploy the API and
web app, then start the workers. New code fails against the old schema.

The previous workers, API and web app run against the new schema, so a code
rollback needs no schema change. While they run, a late replay can again revert
event text, feed gaps are not recorded and new signals have no strategy version. When the new
workers start again they treat the whole time since the last checkpoint as a gap.
To skip that backfill, set `NEWS_GAP_RECOVERY_ENABLED=false`; the gap is then
recorded as unresolved.

To turn off one behaviour, add a migration that drops its trigger. No data is lost:

| Behaviour | Trigger |
| --- | --- |
| Ignore late replays of event text | `news_events_apply_revision` on `news_events` |
| Keep replaced article text | `news_articles_record_revision` on `news_articles` |
| Keep the first receipt time and recovered label | `news_events_keep_first_receipt` on `news_events` |
| Count worker errors | `worker_status_count_errors` on `worker_status` |
| Record original predictions | `signals_record_prediction` on `signals` |

## 7. Performance changes (`20261220000200` to `20261221000300`)

These add columns, tables, triggers and functions. The only existing row they
change is the single row of trade totals, which gains totals after fees. Old
orders and positions are marked "fees not recorded". Skip reasons, order states
and signal outcomes start from the upgrade; nothing earlier is filled in.

Deploy in the same order as section 6: stop the workers, apply the migrations,
deploy the API and web app, then start the workers.

The previous workers, API and web app run against the new schema, so a code
rollback needs no schema change. While they run, account snapshots do not
record holdings, deposits and benchmark prices are not updated, and signals wait to be
measured. The new workers catch up on all of these except the holdings.

To stop measuring signals and updating SPY prices, set
`OUTCOME_TRACKING_ENABLED=false`. To turn off one recording, add a migration that
drops its trigger. No data is lost:

| Behaviour | Trigger |
| --- | --- |
| Record order states | `orders_record_created` and `orders_record_change` on `orders` |
| Start measuring new signals | `signals_track_outcome` on `signals` |

Do not drop `positions_trade_totals` on `positions`: the portfolio page needs it.

## 8. Signal and news pages (`20261222000100` to `20261222000400`)

These add functions, indexes and two columns on `signal_outcomes`. The only
existing rows they change are in `signal_outcomes`, which gain the category their
news has at the upgrade. They also drop `signals_ticker_idx`, which the new
`signals_ticker_feed_idx` replaces. Daily prices after a signal are kept from the
upgrade on; signals measured earlier show only their last close.

Deploy in the same order as section 6: stop the workers, apply the migrations,
deploy the API and web app, then start the workers. The new API needs the new
functions, so do not deploy it first.

The news page reads `news_articles`. If older events are not linked to articles
yet, run the article backfill in the [runbook](migration-runbook.md) first;
until then the page leaves them out. No news is lost.

The previous workers, API and web app run against the new schema, so a code
rollback needs no schema change. While the previous workers run, measured signals
do not keep their daily prices, and this is not filled in later.

## 9. Accounts, watchlists and alerts (`20261222000500` to `20261222001000`)

These add tables, functions and one trigger on `signals`, and replace `signal_feed`
with a version that also takes a list of symbols. No existing row changes, and signals
saved before the upgrade never alert.

The API and web app must be deployed together, because the new API refuses dashboard
requests without a session and the old web app sends none. Give the API
`DASHBOARD_USER` and `DASHBOARD_PASSWORD` too, or the shared login stops working. Then:
stop the workers, apply the migrations, deploy the API and web app, and start the
workers. Everyone signs in again on the new page.

The previous code runs against the new schema, so roll back the API and web app
together and leave the database alone. The previous web app asks for the shared login
in a browser prompt and needs `DASHBOARD_USER` and `DASHBOARD_PASSWORD`. Accounts,
watchlists and alert settings are kept but cannot be used meanwhile.

To stop alerts:

| To stop | Do this |
| --- | --- |
| Delivery | Set `ALERT_DELIVERY_ENABLED=false` and restart the workers. Alerts older than an hour are not sent when it is turned on again |
| Matching new signals | Add a migration that drops the trigger `signals_queue_alerts` on `signals` |
| Every session | `delete from public.user_sessions;` |

## 10. Landing page and beta (`20261223000100` to `20261223000300`)

These add the tables `beta_requests`, `usage_consent`, `usage_events` and `feedback` with
their functions. No existing row or table changes. Apply the migrations, then deploy the
API, then the web app. The workers need no new version.

The landing page is now at `/` and the signal list at `/signals`. Signed-in people are
sent on from `/`, and older links such as `/?ticker=ABC` keep their filters.

The previous code runs against the new schema, so roll back the web app, then the API,
and leave the database alone. Requests, choices, events and feedback are kept.

| To stop | Do this |
| --- | --- |
| Beta requests | Empty `SUPPORT_EMAIL` and restart the API; the form disappears |
| Usage events | Add a migration that revokes `execute` on `record_usage` from `service_role`; pages keep working |

These tables hold personal data. To delete it, follow [beta](beta.md).
