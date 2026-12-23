export type FeedStatus = { state: "live" | "quiet" | "delayed" | "reconnecting" | "stopped" | "unknown"; checked_at: string;
  last_ingested_at: string | null };

const PRIVATE_LINKS = [["/signals", "Signals"], ["/news", "News"], ["/watchlists", "Watchlists"], ["/alerts", "Alerts"], ["/performance", "Performance"], ["/portfolio", "Portfolio"], ["/feedback", "Feedback"]] as const;
const VISITOR_LINKS = [["/sample", "Sample"], ["/signals", "Sign in"]] as const;
const SAMPLE_LINKS = [["/sample", "Sample signals"], ["/sample/performance", "Sample performance"]] as const;

export function navigation(pathname: string) {
  if (pathname === "/sign-in" || pathname === "/unsubscribe") return { sample: false, signedOut: true, mode: "", links: [] };
  if (pathname === "/") return { sample: false, signedOut: true, mode: "", links: VISITOR_LINKS.map(([href, name]) => ({ href, name, current: false })) };
  const sample = pathname === "/sample" || pathname.startsWith("/sample/");
  // A signal page belongs to the signal list it was opened from.
  const current = pathname.startsWith("/signals/") ? "/signals" : pathname.startsWith("/sample/signals/") ? "/sample" : pathname;
  return { sample, signedOut: false, mode: sample ? "Invented sample data" : "Paper trading, no real money",
    links: (sample ? SAMPLE_LINKS : PRIVATE_LINKS).map(([href, name]) => ({ href, name, current: href === current })) };
}

const FEED = {
  live: ["●", "live"], quiet: ["○", "connected, but no news in the last 30 minutes"], delayed: ["▲", "running behind"],
  reconnecting: ["▲", "reconnecting"], stopped: ["■", "stopped"], unknown: ["?", "never started"],
};
export function describeFeed(feed: FeedStatus | null, error: string): { symbol: string; text: string } {
  if (error) return { symbol: "?", text: "News feed: could not be checked" };
  if (!feed) return { symbol: "…", text: "News feed: checking" };
  const [symbol, text] = FEED[feed.state] ?? FEED.unknown;
  return { symbol, text: "News feed: " + text };
}
