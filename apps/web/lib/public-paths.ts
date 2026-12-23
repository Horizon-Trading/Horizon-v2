// The only paths served without signing in: the landing, sign-in and unsubscribe pages, the synthetic sample
// pages with the API responses behind them, whether the news feed is running, and files
// for search engines and link previews.
// Exact matches, so nothing else can slip through.
const PUBLIC_PATH = /^(\/|(\/api)?\/sample(\/performance|\/signals\/[0-9a-f-]{36})?|\/api\/feed-status|\/sign-in|\/api\/session|(\/api)?\/unsubscribe|\/api\/beta|\/api\/usage\/sample|\/robots\.txt|\/sitemap\.xml|\/opengraph-image\.jpg)$/;
export const isPublicPath = (pathname: string) => PUBLIC_PATH.test(pathname);
