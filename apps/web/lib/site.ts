// The website's own public address. Everything that needs a full address uses
// this, so moving to another domain is one setting. Pages read it when they are
// built. Without it, pages simply have no canonical address.
export function siteUrl(setting = process.env.PUBLIC_BASE_URL): URL | null {
  if (!setting?.trim()) return null;
  const url = URL.canParse(setting) ? new URL(setting) : null;
  const local = url && ["localhost", "127.0.0.1"].includes(url.hostname);
  if (!url || !(url.protocol === "https:" || (local && url.protocol === "http:")) || url.pathname !== "/" || url.search || url.hash || url.username)
    throw new Error("PUBLIC_BASE_URL must look like https://horizon.example, without a path");
  return url;
}

// Pages for search engines.
export const LISTED_PAGES = ["/", "/sample", "/sample/performance"];

// The only pages another service, such as a sign-in or payment provider, may send
// people back to. Enter exactly these addresses at the provider.
const CALLBACK_PATHS = ["/sign-in"];
export function callbackUrls(setting?: string): string[] {
  const base = siteUrl(setting);
  return base ? CALLBACK_PATHS.map(path => new URL(path, base).href) : [];
}
