import type { Database } from "@/types/database.types";
import type { NewsEvent } from "./NewsEvent";
import type { MarketSnapshot } from "./MarketSnapshot";
type SignalRow = Database["public"]["Tables"]["signals"]["Row"];
// Times are UTC; null means the time was never recorded.
export type TimingStage = { stage: "published" | "received" | "snapshot_available" | "signal_created"; at: string | null;
  seconds_since_published: number | null; out_of_order: boolean };
// What one strategy version first predicted. Never changes once stored.
export type Prediction = Omit<Database["public"]["Tables"]["signal_predictions"]["Row"], "id" | "signal_id">;
// How the price moved after a signal. The list only has the first two fields.
export type SignalOutcome = { status: "pending" | "measured" | "missing_price"; return_fraction: number | null; horizon_sessions?: number;
  reference_date?: string | null; reference_price?: number | null; outcome_date?: string | null; outcome_price?: number | null;
  session_prices?: { date: string; close: number | null }[] | null };
// Results of earlier signals of the same kind; null when they cannot be compared.
export type Comparable = { strategy_version: string; event_type: string; direction: string; horizon_sessions: number;
  signals: number; median: number | null; lowest: number | null; highest: number | null };
// Detail shape returned by GET /signals/{id}.
export type Signal = SignalRow & { news_event: NewsEvent | null; market_snapshot: MarketSnapshot | null; timing: TimingStage[];
  predictions?: Prediction[]; direction?: string | null; outcome: SignalOutcome | null; comparable?: Comparable | null };
// Feed shape returned by GET /signals (mirrors signal_feed() in the database).
export type SignalSummary = Omit<SignalRow, "analysis" | "strategy_version"> & {
  direction: string | null;
  trade_state: "traded" | "ordered" | "skipped" | "not_evaluated";
  outcome: SignalOutcome | null;
  news_event: Pick<NewsEvent, "id" | "provider" | "ticker" | "title" | "event_type" | "published_at"> | null;
  market_snapshot: Pick<MarketSnapshot, "id" | "price" | "volume" | "relative_volume" | "captured_at"> | null;
};
