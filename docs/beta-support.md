# Beta support and incidents

## Rehearsal

`scripts/rehearse_beta.py` walks through the beta: sample, sign-in, watchlist, signal
details, performance, one sandbox alert, a news feed outage, recovery and sign-out. It
runs only on a local system or one with `staging`, `test`, `dev` or `preview` in its
name, and removes the records it created. It needs Python, `psql` and the workers' setup.

1. Use a test database with all migrations, and a test account made as described in
   [accounts](accounts.md).
2. Stop the workers, so that they do not deliver the alert first or overwrite the
   simulated outage. Keep `PAPER_TRADING_ENABLED=false`.
3. Set the variables for the workers as usual, plus these, and run it from the repository:

```sh
export REHEARSAL_DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres
export REHEARSAL_EMAIL=... REHEARSAL_PASSWORD=...
python3 scripts/rehearse_beta.py --web http://localhost:3000
```

Results so far:

| Date | System | Result |
| --- | --- | --- |
| December 23, 2026 | Production build of the web app, the API and the alert worker on one computer, PostgreSQL 18, with a stand-in for Supabase Auth and its REST interface | Passed twice in a row |

Still to do: run it on a real staging deployment with Supabase.

## Before inviting people

- [ ] The rehearsal passes on staging.
- [ ] Data permissions are confirmed for what beta members see ([display rights](display-rights.md)).
- [ ] `SUPPORT_EMAIL` is set and someone reads it every trading day.
- [ ] Public sign-ups are off in Supabase, and each member has an account.
- [ ] `ALERT_DELIVERY_ENABLED` is as intended. Alerts are written to files, not mailed.
- [ ] A database backup exists and restoring it has been tried.

## Common questions

| Question | Check | Do |
| --- | --- | --- |
| "I cannot sign in" | Does the user exist and is it confirmed in Supabase? | Set a new password there. If many people fail at once, see the limit in [accounts](accounts.md) |
| "I got no alert" | `select a.status, a.reason, a.created_at from alerts a join auth.users u on u.id = a.owner_id where u.email = '...' order by a.created_at desc limit 20;` | Explain the reason ([list](accounts.md#alerts)). No row: the symbol was not on the chosen watchlist, or alerts were off |
| "The news looks old" | Feed state at the top of the page, and `/api/status` | See the outage below |
| "Delete my data" | The request comes from the account's address | Follow [beta](beta.md) |
| "Is this a real trade?" | | No. Horizon only trades on paper |

Never ask for a password. Never send a member another member's data.

## News feed outage

1. The page shows "reconnecting", "running behind" or "stopped". Signals stop or arrive
   late; existing pages keep working.
2. Read `/api/status`: the `news_stream` row, `open_gaps` and `recovery_backlog`.
3. "Stopped" means no heartbeat: restart the one worker. "Reconnecting" for more than 15
   minutes: check Alpaca's status page and the credentials.
4. If it lasts over an hour in market hours, tell members. Do not promise alerts for the
   missed time.
5. The worker fetches missed news by itself. Those signals appear, but never alert, and
   nothing is stored twice.
6. Afterwards check that `open_gaps` is 0 and that the state is "live" or "quiet".

For database problems see [incident recovery](incident-recovery.md).

## Wrong or unwanted alerts

1. Set `ALERT_DELIVERY_ENABLED=false` and restart the workers. Waiting alerts expire
   after an hour.
2. Find the cause in `alerts` before turning delivery on again.

## Private data exposed

1. Take the web app offline.
2. End every session: `delete from public.user_sessions;`
3. Replace `HORIZON_API_TOKEN`, the shared password and the Supabase secret key.
4. Keep the logs, write down what was exposed, to whom and when, and get legal advice
   about telling the people affected.
