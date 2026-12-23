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
