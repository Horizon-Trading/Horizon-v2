# Moving to a standalone domain

One setting, `PUBLIC_BASE_URL`, holds the website's address, for example
`https://horizon.example`. No path.

| Used by | For | Read |
| --- | --- | --- |
| Web | Canonical links, social preview, `robots.txt`, `sitemap.xml` | When the site is **built** |
| Workers | Links in alert messages | When the worker starts |

A wrong value stops the web build. Without a value, pages have no canonical address and
the sitemap is empty. Preview deployments should leave it empty or use their own
address, so that search engines do not mix them up with the real site.

`callbackUrls()` in `apps/web/lib/site.ts` lists the only pages other services may send
people back to. Today that is `/sign-in`.

## Before the change

1. Choose the domain and check its trademark and ownership. This is the owner's decision.
2. Set `PUBLIC_BASE_URL` to a staging address and deploy there. Check:
   - `/` shows the landing page, and its source has the staging address in `canonical`
     and `og:image`;
   - `/robots.txt` and `/sitemap.xml` show the staging address;
   - signing in and out works, and an alert message (sandbox) links to staging.
3. Write down the current DNS records and lower their TTL to 300 seconds a day ahead.

## The change

1. Add the domain at the web host and create exactly the DNS records it asks for.
2. Wait until the host shows a valid TLS certificate for the domain and for `www`.
   Check that `http://` redirects to `https://`.
3. In Supabase, set the Auth "Site URL" to the new address and "Redirect URLs" to the
   callback pages above.
4. Set `PUBLIC_BASE_URL`, **rebuild** the web app and restart the workers.
5. Repeat the staging checks on the new domain. Everyone signs in again, because
   sessions belong to one domain.
6. Redirect the old domain to the new one with permanent (308) redirects. Keep it
   registered: older alert messages link to it.

## Rollback

1. Set `PUBLIC_BASE_URL` back, rebuild the web app and restart the workers.
2. Restore the Supabase addresses.
3. Remove the redirect from the old domain first, then restore the old DNS records if
   they were changed. With a TTL of 300 seconds this takes minutes.

No data changes in either direction. Add an HSTS header only after the new domain has
worked for a week, because browsers remember it and it cannot be rolled back quickly.
