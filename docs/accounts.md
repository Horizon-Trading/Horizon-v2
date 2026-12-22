# Accounts and sign-in

`/sign-in` accepts two kinds of login:

- **An account**: an email address and password held by Supabase Auth. It can see the
  dashboard and has its own data.
- **The shared login** (`DASHBOARD_USER`, `DASHBOARD_PASSWORD`): sees the dashboard, but
  has no personal data. Leave the password empty to turn it off.

There is no public registration. Create an account in the Supabase dashboard under
Authentication → Users → Add user, with "Auto confirm user" ticked. Turn off
"Allow new users to sign up" in the hosted project's Auth settings; locally
`supabase/config.toml` does this.

## How it works

1. The web server passes the name and password to FastAPI, which checks them.
2. FastAPI creates a session that lasts 30 days and stores only a hash of its token in
   `user_sessions`.
3. The web server puts the token in an `HttpOnly`, `SameSite=Lax` cookie, `Secure` in
   production. Page scripts never see it.
4. FastAPI checks the session on every private request. The user id always comes from the
   session, never from the request.

Signing out deletes the session, so a copied token stops working, and loads a new page
with an empty browser cache. Other open tabs go to the sign-in page at their next refresh.
With several API instances, another instance can accept the old token for up to five
seconds.

Requests that change something must come from the site itself (`Origin` check).

## Locking someone out

Deleting the user in Supabase also deletes their sessions and data. To end sessions but
keep the account, for example after a password change:

```sql
delete from public.user_sessions where email = 'person@example.com';
```

Supabase limits failed attempts. It sees them all coming from the API server, so many
failures by one visitor can briefly block sign-in for everyone.

Without `DASHBOARD_PASSWORD` and outside production, the dashboard is open and only
account data needs signing in.
