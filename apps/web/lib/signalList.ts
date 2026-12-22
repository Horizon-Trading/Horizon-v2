import type { SignalSummary } from "./types/Signal";
import { signedPercent } from "./performance.ts";

const FILTERS = ["ticker", "direction", "min_score", "from", "to", "cursor"];

// The filters of a page address, in a fixed order and without anything else.
export function listQuery(params: { get: (name: string) => string | null }, changes: Record<string, string> = {}): string {
  const query = new URLSearchParams();
  for (const name of FILTERS) {
    const value = (changes[name] ?? params.get(name) ?? "").trim();
    if (value) query.set(name, value);
  }
  return query.size ? "?" + query : "";
}

export type SignalPage = { rows: SignalSummary[]; nextCursor: string | null; newCount: number };

// Refreshing updates the rows on screen but never moves them: newer signals are
// only counted, and shown when the reader asks.
export function mergePage(shown: SignalPage, fresh: SignalPage): SignalPage {
  const first = shown.rows[0];
  if (!first) return fresh;
  const latest = new Map(fresh.rows.map(row => [row.id, row]));
  const known = new Set(shown.rows.map(row => row.id));
  const newer = fresh.rows.filter(row => !known.has(row.id) && Date.parse(row.created_at) >= Date.parse(first.created_at));
  return { ...shown, rows: shown.rows.map(row => latest.get(row.id) ?? row), newCount: newer.length };
}

// Words carry the meaning; the symbol only helps scanning.
export function describeDirection(direction: string | null): { symbol: string; text: string } {
  if (direction === "long") return { symbol: "▲", text: "Long: model expects a rise" };
  if (direction === "watch") return { symbol: "○", text: "Watch: not strong enough to buy" };
  return { symbol: "–", text: "Direction not recorded" };
}

const TRADE = { traded: "Traded on paper", ordered: "Order placed, not filled", skipped: "Not traded", not_evaluated: "No trade decision yet" };
export function describeStatus(signal: Pick<SignalSummary, "trade_state" | "outcome">): string {
  const { outcome } = signal;
  const later = !outcome ? "" : outcome.status === "measured" ? ". Price then moved " + signedPercent(outcome.return_fraction)
    : outcome.status === "pending" ? ". Outcome pending" : ". Outcome unknown: no price";
  return TRADE[signal.trade_state] + later;
}

export const categoryName = (category: string | null | undefined) => category ? category[0].toUpperCase() + category.slice(1).replaceAll("_", " ") : "Unclassified";
