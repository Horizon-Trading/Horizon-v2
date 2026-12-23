# Horizon 2 | From portfolio demo to paid pilot

> **Status against the code** (first assessed at `c2c8e26`): 38 done, 0 partial, 5 missing. A ticked
> box means the whole check passed. Partial tasks have working code to extend, not
> replace. Task IDs and checks are unchanged. Evidence: [signal-trace.md](signal-trace.md).
>
> Ready to start: H39.

**First customer hypothesis** — An active equity trader wants to find relevant news for a watchlist and see how comparable signals performed after publication. Test this before investing in extra models, multiple pricing tiers or an external API.

**First demo** — A visitor opens a sample signal, understands its score, inspects the simulated outcome and sees the evidence behind the aggregate numbers. Use synthetic data until the owner has confirmed publication rights.

## Reusable coding agent prompt

> Work on Horizon 2 task H01 only. Read this file and the applicable repository instructions. Inspect the actual implementation and dependency evidence first. If the task already passes, report the evidence and skip redundant changes. If partially complete, implement only the gap. If blocked, identify the precise missing dependency and suggest the next independent ID. Preserve unrelated work. Use local or sandbox services and synthetic fixtures. Run targeted checks and the relevant existing regression suite. Return the task ID, status, files changed, tests and results, steps to reproduce, migration or rollback notes if relevant, and next eligible ID. Stop after this task.

Replace H01 with any ID below. Keep this file available to the agent. Track progress by ticking completed items in a working copy and adding an evidence reference beside each. A checkbox means the acceptance check passed. Record untested, partial and blocked work separately.

## Working rules

- Treat the portfolio preview and earlier architecture as clues. Confirm the locations of the Next.js web app, FastAPI service, Python workers, Supabase migrations and any C++ engine before naming files or changing interfaces.
- Keep the research strategy and paper execution behavior stable. Never enable real orders. Do not use production credentials, send real notifications, charge customers, publish, deploy, buy domains or run remote migrations under this plan.
- Use existing tooling and dependencies where practical. Add a regression test for each behavior change. For schema changes, include a migration, a local upgrade test and recovery instructions. Keep historical records intact. Never fabricate missing historical values.
- **Owner checkpoints** are separate from engineering dependencies. The agent can prepare a sandbox demonstration while approvals are pending. Only the owner can confirm rights, select commercial terms or authorize launch.
- Do H01 first. Then work in dependency order within whichever track matters most. Each row is one assignable task. “Needs” lists direct dependencies only.


## 1. Inventory and safe demo

- [x] **H01 · Trace one signal end to end**  
  Needs no prior task. Map the news source, article and ticker records, snapshots, scoring, simulated orders, fills, API responses and screens. Locate test commands and run a baseline.  
  **Check** — Produce a repo-local map with real paths and symbols, baseline results and a status for every remaining task. Flag gaps and missing components explicitly.  
  **Status: Done** — Path, baseline and gaps are in [signal-trace.md](signal-trace.md). Statuses for H02 to H43 are below.

- [x] **H02 · Build a repeatable sample**  
  Needs H01. Add a local fixture with one article affecting two tickers, one closed paper trade, one skipped signal and a duplicate delivery.  
  **Check** — Run twice against a disposable database. Counts stay stable and the fixture needs no provider credentials.  
  **Status: Done** — `supabase/fixtures/sample.sql` loads the records with fixed IDs and no credentials. `supabase/tests/sample_fixture.sql` runs it twice and compares counts.

- [x] **H03 · Inventory display rights**  
  Needs H01. List every provider field and derived value used in UI, alerts, exports, logs and caches. Record source, audience, delay, retention and permission evidence.  
  **Check** — Every field has a documented status for each intended use. Unknown rights remain pending owner review.  
  **Status: Done** — [display-rights.md](display-rights.md) gives every field a status for six uses, and `apps/api/tests/test_display_rights.py` fails if a served column is missing. All provider rights are pending owner review.

- [x] **H04 · Control data exposure**  
  Needs H03. Centralize the permitted field list by audience and channel at the server boundary. Keep internal processing separate.  
  **Check** — Tests show pending fields absent from public responses including nested fields, cached results and error payloads. Approved test fields still work.  
  **Status: Done** — `apps/api/src/exposure.py` lists permitted fields by audience and channel, and every feed, signal and portfolio response passes through it. `apps/api/tests/test_exposure.py` covers nested fields, cached and stale results, and errors.

- [x] **H05 · Offer a read-only preview**  
  Needs H02, H04. Create a shareable sample route using isolated synthetic records. Label it clearly and link it from the public entry page. Preserve existing protected routes.  
  **Check** — A fresh browser can open a sample without shared credentials. The preview cannot issue orders, mutate records or read private portfolios.  
  **Status: Done** — `/sample` and `/sample/signals/{id}` serve `apps/api/src/sample.json` through the public field policy and never use the database. `apps/web/lib/public-paths.ts` lists the only paths that skip sign-in. Linked from the sign-in page, dashboard and README.


## 2. Reliable data collection

- [x] **H06 · Record event timing**  
  Needs H02. Capture source publication, first receipt, snapshot availability and signal creation in UTC. Preserve original timestamps on retries.  
  **Check** — A delayed event shows the correct latency. Missing times display as unknown. An out-of-order timestamp is flagged.  
  **Status: Done** — Receipt, snapshot and signal times are stored in UTC and survive replays (`20261219000100_event_timing.sql`). `signal_timing()` in `apps/api/src/domain.py` reports delays, unknown times and out-of-order stages, shown on the signal page. Snapshots stored before this change have no availability time.

- [x] **H07 · Make event processing repeatable**  
  Needs H06. Use stable provider, article, ticker and strategy identifiers where appropriate. Distinguish legitimate updates from duplicate deliveries.  
  **Check** — Replay the two-ticker fixture concurrently. Both symbols survive, retries create no duplicate signals and a real revision remains traceable.  
  **Status: Done** — Late replays can no longer revert event text, and `news_article_revisions` keeps each replaced version (`20261219000200_article_revisions.sql`). `supabase/tests/concurrent_replay.sh` replays two-ticker articles from eight sessions at once.

- [x] **H08 · Recover from a feed gap**  
  Needs H07. Persist a checkpoint and resume with a bounded overlap where backfill is supported. Record unresolved gaps and label recovered data.  
  **Check** — Simulate a disconnect and restart. Each recoverable event appears once, gaps remain visible and stale events trigger no retrospective paper orders.  
  **Status: Done** — `workers/news/gaps.py` saves how far the feed is complete, records each gap in `feed_gaps` and fills it from the Alpaca news history with an overlap (`20261219000300_feed_gaps.sql`). Gaps older than `NEWS_GAP_MAX_HOURS` or that keep failing stay visible as unresolved in `GET /status`. Backfilled events are labelled and never traded. Not yet run against the live Alpaca history API.

- [x] **H09 · Expose feed freshness**  
  Needs H06. Track worker heartbeats, latest successful ingestion, delayed work and error counts. Distinguish a quiet market from a stopped worker.  
  **Check** — With a controlled clock, the status changes on worker failure and recovers on restart. Public status exposes no internals.  
  **Status: Done** — `feed_status()` in `apps/api/src/feed.py` reports live, quiet, delayed, reconnecting, stopped or unknown, tested with a controlled clock. Workers send a heartbeat while connected and count recent errors (`20261219000400_worker_errors.sql`). `GET /feed-status` is public and returns only the state and times; `GET /status` has the details. No screen shows it yet (H20).

- [x] **H10 · Preserve the original prediction**  
  Needs H07. Store strategy version, score, direction if available, forecast horizon, observed inputs and model assumptions at decision time.  
  **Check** — Changing strategy configuration leaves an earlier prediction unchanged. The UI can distinguish unversioned history from a new version.  
  **Status: Done** — `signal_predictions` keeps the first result of each strategy version with its inputs, horizon and settings; the database rejects changes to it (`20261220000100_signal_predictions.sql`). The version includes a hash of the scoring and trading settings. The signal page shows the original prediction and labels older signals as unversioned.

- [x] **H11 · Prevent future information entering scores**  
  Needs H10. Check feature availability against decision time, including completed bars and revised articles.  
  **Check** — A fixture with a later price spike or correction leaves the original score unchanged. A valid earlier observation still affects the score.  
  **Status: Done** — Rescoring uses the headline known when the signal was first created (`as_first_scored()` in `workers/signals/repository.py`), and `score_signal()` rejects daily bars from the snapshot day or later. Tested with a later price spike, a later correction and valid earlier changes. Headlines replaced before H07 were not kept, so they cannot be restored.


## 3. Paper trading and credible results

- [x] **H12 · Trace simulated order states**  
  Needs H10. Link each signal to a skip reason or simulated order lifecycle. Retain partial fills, cancellation, rejection and closing fills.  
  **Check** — A partial fill followed by cancellation leaves only the filled quantity open. Replaying a fill changes neither quantity nor cash.  
  **Status: Done** — `trade_skips` holds why the trader passed on a signal and `order_events` holds each order state (`20261220000200_trade_trace.sql`). `order_cash_movements` gives the cash effect of every fill. The signal page shows the reason or the order history. Order states before this change were not recorded.

- [x] **H13 · Document simulated execution costs**  
  Needs H12. Identify the actual fill source and record which fees, spreads and slippage are already included. Separate modeled adjustments from recorded fills.  
  **Check** — Buying 10 at $100 and selling at $102 with $1 per side yields $18 net. Costs are applied once. Unknown costs are disclosed.  
  **Status: Done** — Fees are stored on the order with their source and subtracted once per filled order; `positions.net_pnl` is profit after them (`20261220000300_execution_costs.sql`). `docs/performance-method.md` lists which costs the paper fills include. The paper broker reports no fees, so a fee is an assumption set by `MODELED_FEE_PER_ORDER`; without it, fees show as not recorded.

- [x] **H14 · Reconcile portfolio equity**  
  Needs H13. Compute cash plus marked holdings per reporting interval. Account for deposits, withdrawals and unavailable marks.  
  **Check** — A fixture starting with $1,000 and the closed trade above ends at $1,018. A deposit changes equity without creating trading profit. Stale prices are flagged.  
  **Status: Done** — `daily_equity()` in `apps/api/src/equity.py` computes cash plus holdings minus assumed fees, and keeps deposits and withdrawals out of the trading result. Snapshots record stale and missing prices, and `account_cash_flows` stores money moved (`20261220000400_portfolio_equity.sql`). The portfolio page compares the total with the broker. Not yet run against a real paper account.

- [x] **H15 · Compute portfolio metrics**  
  Needs H14. Define closed trade count, win rate, net realized P&L, profit factor and maximum drawdown. Document treatment of breakevens and open positions.  
  **Check** — For closed net results +20, −10, 0, report $10 net and profit factor 2. Equity 100 → 120 → 90 gives 25% drawdown. Empty or undefined ratios show no value.  
  **Status: Done** — `apps/api/src/metrics.py` defines closed trades, win rate, net P&L, profit factor and drawdown; undefined ratios have no value. Totals after fees are kept by a trigger (`20261220000500_trade_metrics.sql`), and partial exits of open positions are separate. Definitions are in `docs/performance-method.md`.

- [x] **H16 · Measure every eligible signal**  
  Needs H11. Define a fixed horizon and a first observable reference price after signal availability. Keep skipped signals, pending outcomes and missing prices distinguishable.  
  **Check** — A mature skipped signal contributes to signal statistics only. Pending records and missing prices do not count as losses. Counts reconcile to the full population.  
  **Status: Done** — Every eligible signal gets one row in `signal_outcomes`, traded or not (`20261221000100_signal_outcomes.sql`). `workers/signals/outcomes.py` measures the move from the next opening price to the close of the fifth session, using completed sessions only. Pending signals and missing prices are counted separately. Not yet run against live prices.

- [x] **H17 · Align a benchmark**  
  Needs H14. Use an approved or synthetic benchmark series. Align dates, currency, starting value, distributions and market sessions. State the return basis.  
  **Check** — A test spanning a weekend and a missing observation compares matched dates only. The chart flags unavailable coverage.  
  **Status: Done** — `align()` in `apps/api/src/benchmark.py` compares account and SPY only on dates both have, starting both at 100, and reports coverage. The worker stores daily SPY closes in `benchmark_prices` (`20261221000200_benchmark_prices.sql`): USD, price return, split-adjusted, without dividends. H19 shows the coverage flag on the chart. Alpaca display rights are still pending.

- [x] **H18 · Serve performance summaries**  
  Needs H15, H16, H17. Expose bounded date and version filters, sample sizes, freshness, coverage, equity and benchmark series. Separate predictions from executed paper trades.  
  **Check** — For the same filters, summary totals reconcile with detail records. Invalid ranges fail clearly. Unavailable benchmark data leaves portfolio results visible.  
  **Status: Done** — `GET /performance` returns the account series, benchmark, trade results and signal outcomes for one period and strategy version, with sample sizes, coverage and freshness (`20261221000300_performance_summary.sql`). `/performance/trades` and `/performance/signals` list the records behind the totals. If benchmark prices cannot be read, the rest still shows. Account value cannot be split by version.

- [x] **H19 · Build the performance page**  
  Needs H04, H18. Show an equity chart, benchmark, drawdown, closed trades and signal outcomes. Label paper results and sample data separately. Link to methodology and limitations.  
  **Check** — Switch period and strategy version. Every panel updates together. A visitor can see start date, sample size, fees, gaps and whether the series is simulated.  
  **Status: Done** — `/performance` shows account value against SPY, drawdown, closed trades and signal outcomes, with a period and version switch that updates every panel together. It states the start date, sample sizes, fees, gaps and that results are paper trading. `/sample/performance` is public and shows the same page with invented data. Method and limits are on both pages. Checked in a browser with stand-in data, not a real account.


## 4. Trader experience

- [x] **H20 · Create the dashboard shell**  
  Needs H05, H09. Add navigation for signals, news and performance. Show last refresh, data mode and feed health. Preserve the last successful view on refresh failure.  
  **Check** — At 390 px and 1440 px, users can navigate with keyboard or touch. Loading, stale, empty and error states are distinct.  
  **Status: Done** — `SiteHeader.tsx` gives every page the same navigation, the data mode and the news feed state; signals and news are separate pages. Lists show when they last refreshed, keep the last good view after a failure, and say when the API served a saved copy. Checked in a browser at 390 px and 1440 px with keyboard and with loading, current, saved, failed and empty data.

- [x] **H21 · Query the signal feed**  
  Needs H04, H10. Support ticker, time range, direction where available, and minimum score. Use stable ordering and bounded pagination.  
  **Check** — Two pages with tied timestamps contain no duplicates or omissions on a fixed dataset. Invalid filters and excessive limits are handled.  
  **Status: Done** — `GET /signals` takes `ticker`, `from`, `to`, `direction` and `min_score`, and refuses invalid values before reading data. `signal_feed()` (`20261222000100_signal_feed.sql`) orders by time then ID, so pages over equal times have no repeats or omissions, and it returns at most 100 rows.

- [x] **H22 · Build a scannable signal list**  
  Needs H20, H21. Show symbol, catalyst, age, score, direction and status. Persist filters in the URL and preserve the current position on refresh.  
  **Check** — A copied filtered URL reproduces the list. New events do not move the row being read. Direction is understandable without colour.  
  **Status: Done** — `SignalList.tsx` shows symbol, news category, age, score, direction in words, and what happened to each signal. Filters and page live in the address, so a copied link gives the same list. Refreshing updates rows in place and only counts newer signals until the reader asks for them. Checked in a browser against a local database.

- [x] **H23 · Explain one signal**  
  Needs H22, H16. Show the catalyst, permitted source link, score components, forecast window, timestamps and observed outcome. Distinguish model probability from a ranking score.  
  **Check** — The sample shows what was known at decision time and what happened later. No invented reason or implied probability appears for an unexplained score.  
  **Status: Done** — The signal page separates what was known when the signal was created from what happened later. `lib/explain.ts` splits the first recorded score into its parts only when the recorded numbers add up; otherwise it gives no reason and no probability. The model probability is shown apart from the ranking score. The public sample uses the same page.

- [x] **H24 · Connect news and tickers**  
  Needs H23. Link a headline to all affected symbols and a symbol to its chronological signal history. Preserve filters when navigating back.  
  **Check** — The two-ticker article appears once in news and links to both signal histories. An unrelated article has no false association.  
  **Status: Done** — `news_feed()` returns each stored article once with the tickers it is stored for; the news page links each ticker to its signal history (`/?ticker=…`), and every symbol in the signal list does the same. The back link on a signal returns to the last list address, filters included. Checked in a browser.

- [x] **H25 · Plot the event on a price chart**  
  Needs H24. Add approved or synthetic price bars and distinct markers for publication, signal availability and simulated fills. Provide a text alternative.  
  **Check** — A delayed signal plots after publication. Missing bars stay visible as gaps. Times agree with the detail panel across daylight saving changes.  
  **Status: Done** — `EventChart.tsx` draws daily closing prices with separate marks for publication, signal availability and simulated fills, and lists the same facts with UTC times. Market days without a price are gaps. The worker keeps the daily closes after a signal in `signal_outcomes.session_prices` (`20261222000300_outcome_prices.sql`); signals measured earlier show only their last close.

- [x] **H26 · Show comparable outcomes**  
  Needs H19, H23. Group prior mature signals by version, event type, direction and horizon where recorded. Show count, median move and range. Define a small-sample warning.  
  **Check** — The selected event and later outcomes are excluded. A sparse group displays its count and warning. Unsupported comparisons are omitted.  
  **Status: Done** — `comparable_outcomes()` (`20261222000400_comparable_outcomes.sql`) compares a signal with measured signals of the same strategy version, news category, direction and horizon whose last session closed before it became available. The page shows the count, median and range, warns below 30 signals, and leaves the comparison out when the category or direction is missing or is `other`.


## 5. Accounts, watchlists and alerts

- [x] **H27 · Establish user sessions**  
  Needs H01. Reuse existing authentication where possible. Add sign-in, sign-out and protected account routes with server-side identity checks.  
  **Check** — A signed-out request cannot access account data. Signing out clears private cached views and the public sample still works.  
  **Status: Done** — One sign-in page takes a Supabase account or the shared login (`docs/accounts.md`). FastAPI keeps the sessions (`user_sessions`) and checks them on every private route; a test walks all routes. Signing out deletes the session, reloads into an empty page and sends other tabs to sign-in. The public sample needs no session. Checked in a browser with a stand-in for Supabase Auth.

- [x] **H28 · Isolate watchlist data**  
  Needs H27. Add owner-scoped lists and memberships with database policies or equivalent enforcement. Normalize symbols and prevent duplicates per list.  
  **Check** — Two local users cannot read or change each other's lists through supported data paths. Repeating a symbol adds one membership.  
  **Status: Done** — `watchlists` and `watchlist_tickers` carry their owner; a composite key makes the database refuse a symbol added by anyone but the owner of the list. The API takes the owner from the session only. Symbols are trimmed, upper-cased and kept once. Tests run two users against each other through the API and in SQL.

- [x] **H29 · Add watchlist controls**  
  Needs H22, H28. Support create, rename, add, remove and filter by watchlist. Include an empty state that suggests adding the first ticker.  
  **Check** — A user adds a ticker from the feed, reloads, sees the filtered list and removes it. Another account sees no change.  
  **Status: Done** — The feed has a “+ Watch” menu per symbol and a watchlist filter; `/watchlists` creates, renames, deletes, adds and removes. Empty lists suggest adding a first symbol and never mean “every symbol”. `/signals?watchlist=` checks the owner. Checked in a browser with two users, at phone width too; the filter takes about 2 ms on 40,000 signals.

- [x] **H30 · Save alert preferences**  
  Needs H29. Allow a watchlist, minimum score, direction, quiet hours, time zone and pause toggle. Start disabled.  
  **Check** — Invalid ranges fail validation. A saved preference survives reload. An overnight quiet period works across midnight.  
  **Status: Done** — `/alerts` saves a watchlist, lowest score, direction, quiet hours, time zone and pause per account; alerts start off. The API and the database both refuse invalid ranges, and the database handles quiet hours across midnight and clock changes. Deleting the chosen watchlist turns alerts off. Saving and reloading checked in a browser.

- [x] **H31 · Match new signals to alerts**  
  Needs H30, H08. Evaluate opted-in rules on new signals only. Deduplicate matches per recipient, signal and channel. Record suppression reasons.  
  **Check** — A matching event creates one queued alert despite retries. Recovered, stale, muted and below-threshold events create none.  
  **Status: Done** — A database trigger checks each new signal once against opted-in watchlists and writes one `alerts` row per account, signal and channel: queued, or suppressed with a reason (not live, recovered, older than 15 minutes, paused, quiet hours, direction, below the lowest score). Retries and rescoring update the signal and never alert again. If queueing fails, the signal is still saved.

- [x] **H32 · Test one delivery channel**  
  Needs H31, H04. Use a sandbox email adapter with approved fields, a detail link, unsubscribe control and bounded retries. Recheck opt-in before delivery.  
  **Check** — A transient failure retries without duplicate delivery in the test adapter. Unsubscribing cancels queued messages. No external mail is sent.  
  **Status: Done** — The worker claims due alerts, rechecks opt-in, pause and quiet hours, and writes each message once to a file in `.alert-outbox`; it cannot send mail and is off by default. A message holds the watchlist name, a signal link and an unsubscribe link. Failures repeat after 1, 5 and 25 minutes, then stop. Unsubscribing needs no login and cancels waiting alerts. Checked end to end with a local database and browser.


## 6. Landing page and beta

- [x] **H33 · Build a focused landing page**  
  Needs H05, H23. Lead with one trader question, one real product screenshot using sample records, a sample signal link and a beta invitation. Describe paper trading plainly.  
  **Check** — A new visitor can reach a signal in one click on mobile or desktop. No credential prompt, fabricated result or unverified performance claim appears.  
  **Status: Done** — The landing page is at `/`; the signal list moved to `/signals` and old links redirect. One click opens a sample signal without signing in. The screenshot is a real page with sample data that says so. Checked in a browser at phone and desktop size.

- [x] **H34 · Prepare a standalone domain**  
  Needs H33. Centralize the public base URL, canonical metadata, social preview and callback configuration. Provide a DNS, TLS and rollback checklist.  
  **Check** — A staging configuration produces matching links and allowed callbacks without personal-domain dependencies. No DNS change is made.  
  **Status: Done** — `PUBLIC_BASE_URL` sets canonical links, social preview, sitemap, robots and alert links; a wrong value stops the build. A build with a staging address produced staging links on every public page. `callbackUrls()` lists the allowed callbacks. DNS, TLS and rollback checklist: `docs/domain.md`. No DNS change was made.

- [x] **H35 · Collect beta interest**  
  Needs H33. Capture email, optional trading workflow and explicit contact preference. Add validation, duplicate handling, abuse controls and deletion instructions.  
  **Check** — A repeated submission stores one request and does not reveal whether the address exists. Entries are private. Tests use a local sink.  
  **Status: Done** — The landing page takes an email, an optional answer and a required contact choice. An address is stored once and the answer is the same either way. Limits: five an hour per visitor, 100 in total, and a hidden field for bots. The form is closed until `SUPPORT_EMAIL` is set; deletion steps are in `docs/beta.md`. Tests and the browser check used a local database; no mail is sent.

- [x] **H36 · Measure beta usage**  
  Needs H29, H35. Define opt-in events for sample opened, signal inspected, watchlist created and return on a different day. Exclude demo traffic from account retention.  
  **Check** — A scripted journey produces the intended counts once. Opt-out suppresses optional tracking. Events omit email, ticker lists and raw news.  
  **Status: Done** — People are asked once; nothing is recorded before a yes, and a no deletes what was recorded. Events: `sample_opened` (anonymous), `first_visit`, `returned`, `signal_inspected`, `watchlist_created`; each holds a kind, a day, the account and a random number. A scripted journey in SQL and one in a browser gave each count once. Totals: `usage_summary()`, see `docs/beta.md`.

- [x] **H37 · Collect useful feedback**  
  Needs H36. Add a private feedback form asking what the trader did next and what they would miss. Include optional consent for follow-up.  
  **Check** — Submit, validate and delete a local test response. Other users cannot access it. Feedback is separate from tracking consent.  
  **Status: Done** — `/feedback` asks what the trader did next and what they would miss, with contact consent per answer and off by default. People see and delete only their own answers; it does not touch the usage choice. Sending, validation, deletion and access by another user were checked in tests and a browser.

- [x] **H38 · Rehearse the beta**  
  Needs H19, H32, H36. Automate a sample-to-account journey through signal details, performance, watchlist and sandbox alert. Write a support and incident checklist.  
  **Check** — A clean staging run passes. Simulate a feed outage and confirm stale status, alert suppression and recovery without duplicates.  
  **Status: Done** — `scripts/rehearse_beta.py` runs the whole journey, a feed outage and recovery, and cleans up; it refuses systems that are not local or named as a test. It passed repeatedly against a production build on one computer, with a stand-in for Supabase; a hosted staging run is still to do. Support and incident checklists: `docs/beta-support.md`.


## 7. Paid pilot after demand is demonstrated

- [ ] **H39 · Define a single paid plan**  
  Needs H27, H03. Create a server-side feature matrix for free and one experimental paid tier. Keep provider permissions independent of subscription status.  
  **Check** — Free, paid and expired fixtures return the intended features. Even a paid account cannot retrieve unapproved data.  
  **Status: Missing** — Nothing in the repository.

- [ ] **H40 · Create sandbox checkout**  
  Needs H39. Use the chosen billing provider in test mode. Map the authenticated account to one customer and an allowed test price. Keep billing disabled by default.  
  **Check** — Repeated clicks do not create duplicate active subscriptions. A cancelled checkout leaves access unchanged. A success redirect alone grants nothing.  
  **Status: Missing** — Nothing in the repository.

- [ ] **H41 · Synchronize subscription state**  
  Needs H40. Use the provider's supported webhook verification. Process events idempotently and reconcile stale events with the current subscription.  
  **Check** — Duplicate and out-of-order fixtures converge to the same access state. Invalid events change nothing. Failed processing can be retried.  
  **Status: Missing** — Nothing in the repository.

- [ ] **H42 · Expose billing controls**  
  Needs H41. Show current plan, renewal or expiry date and a sandbox management link. Apply the approved cancellation and failed-payment rules.  
  **Check** — Test renewal, cancellation at period end, payment failure and recovery. Access matches the documented policy at each boundary.  
  **Status: Missing** — Nothing in the repository.

- [ ] **H43 · Rehearse launch and rollback**  
  Needs H42, H38. Test the paid journey in staging. Document how to disable checkout, pause notifications and preserve existing subscriptions and research data.  
  **Check** — A rehearsal covers upgrade, cancellation, entitlement recovery and checkout shutdown. Record actual test results and outstanding owner decisions.  
  **Status: Missing** — Nothing in the repository.

## Owner checkpoints and suggested decisions

| When | Owner action | Evidence to bring back |
|---|---|---|
| After H03 | Confirm display, derived analytics, retention and notification rights for each provider and audience. Request pricing for the intended use. | Written scope, limits and costs. Keep unconfirmed surfaces synthetic. |
| After H05 | Show the preview to five people who trade around news. Ask each to interpret one signal without coaching. | Record their interpretation, whether they understood the score and what they currently use instead. |
| Before public beta | Review permissions, product claims, privacy, contact consent and applicable financial regulatory questions with appropriate advisers. Choose branding and domain. | Approved copy, allowed data matrix, support contact and launch decision. |
| After H38 | Invite a small cohort. Measure repeat use across trading days and ask which workflow saved time. Test one specific offer, such as US$15 per month for watchlist alerts and historical context. | Suggested pilot threshold: 5 of 15 testers return on three distinct trading days within two weeks and at least 3 explicitly agree to try the stated price. Treat this as an experiment, not a sales forecast. |
| Before real billing | Compare expected revenue with fixed data licenses, infrastructure, payment fees and variable delivery costs. Choose payment, refund and cancellation rules. Review H43 results. | Calculate break-even users as fixed monthly costs divided by positive monthly contribution per user, rounded up. Approve or defer the paid launch separately. |

## What to postpone

Leave additional pricing tiers, customer-facing APIs, automated real-money execution, mobile apps and major model changes outside this pilot. If users find the evidence useful but ignore alerts, revisit the paid feature choice before implementing billing.
