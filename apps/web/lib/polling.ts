// Dashboard refresh cadence. Configurable at build time; bounded so a typo
// cannot turn the dashboard into a tight polling loop.
const configured = Number(process.env.NEXT_PUBLIC_POLL_INTERVAL_SECONDS ?? 60);
export const POLL_INTERVAL_SECONDS = Number.isFinite(configured) ? Math.min(Math.max(configured, 15), 3600) : 60;
export const POLL_INTERVAL_MS = POLL_INTERVAL_SECONDS * 1000;
