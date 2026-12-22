// The only paths served without signing in: the synthetic sample pages and the
// API responses behind them, and whether the news feed is running. Exact matches, so nothing else can slip through.
const PUBLIC_PATH = /^((\/api)?\/sample(\/performance|\/signals\/[0-9a-f-]{36})?|\/api\/feed-status)$/;
export const isPublicPath = (pathname: string) => PUBLIC_PATH.test(pathname);
