# Running the beta

## Requests to join

The form on the landing page appears only when the API has `SUPPORT_EMAIL`, the address
people write to when they want their data deleted. Leave it empty to stop taking
requests. No mail is sent when someone asks to join.

`beta_requests` stores one row per address: email, an optional answer about how the
person trades, and whether they want only the invitation (`invite_only`) or also news
(`updates`). A repeated request changes nothing, and the page gives the same answer
either way. Limits: five requests an hour per visitor and 100 in total.

Read requests in the Supabase SQL editor:

```sql
select created_at, email, contact_preference, workflow from public.beta_requests order by created_at;
```

To invite someone, create their account as described in [accounts](accounts.md) and
write to them yourself. Write about anything else only to people with `updates`.

When someone asks for deletion, check that the message comes from that address, then:

```sql
delete from public.beta_requests where email = 'person@example.com';
```

If they also have an account, delete the user in Supabase under Authentication → Users.
That removes their sessions, watchlists, alerts and everything else tied to the account.
Delete all remaining requests when the beta ends.

## Usage

People are asked once, on the sample and after signing in. Nothing is recorded before a
yes. They can change their mind on `/account`; a no also deletes what was recorded.

| Event | Recorded when |
| --- | --- |
| `sample_opened` | A visitor who agreed opens the sample. Anonymous, never tied to an account |
| `first_visit`, `returned` | An account uses the dashboard: at most one a day (New York time); `returned` on any later day than the first |
| `signal_inspected` | An account opens a signal; once per signal and browser tab |
| `watchlist_created` | An account creates a watchlist |

An event holds its kind, the day, the account and a random number, and nothing about
symbols, signals, stories or addresses. The shared login and the sample never count as
returning accounts. People who said no are missing from every number.

```sql
select * from public.usage_summary('2027-01-04', '2027-01-15');
```

## Feedback

Accounts can write on `/feedback` what they did after their last signal and what they
would miss. They see and delete only their own answers. Email someone about an answer
only if `may_contact` is true for that answer; it does not depend on the usage choice.

```sql
select f.created_at, f.did_next, f.would_miss, case when f.may_contact then u.email end as contact
from public.feedback f join auth.users u on u.id = f.owner_id order by f.created_at desc;
```
