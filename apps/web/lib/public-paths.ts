// The only paths served without signing in: the synthetic sample pages and the
// API responses behind them. Exact matches, so nothing else can slip through.
const PUBLIC_PATH = /^(\/api)?\/sample(\/signals\/[0-9a-f-]{36})?$/;
export const isPublicPath = (pathname: string) => PUBLIC_PATH.test(pathname);
