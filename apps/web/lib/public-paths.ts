// The only paths served without signing in: the sign-in page, the synthetic sample
// pages with the API responses behind them, and whether the news feed is running.
// Exact matches, so nothing else can slip through.
const PUBLIC_PATH = /^((\/api)?\/sample(\/performance|\/signals\/[0-9a-f-]{36})?|\/api\/feed-status|\/sign-in|\/api\/session)$/;
export const isPublicPath = (pathname: string) => PUBLIC_PATH.test(pathname);
