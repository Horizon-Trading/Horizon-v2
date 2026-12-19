import type { Database } from "@/types/database.types";
import type { NewsEvent } from "./NewsEvent";
import type { MarketSnapshot } from "./MarketSnapshot";
type SignalRow = Database["public"]["Tables"]["signals"]["Row"];
// Times are UTC; null means the time was never recorded.
export type TimingStage = { stage: "published" | "received" | "snapshot_available" | "signal_created"; at: string | null;
  seconds_since_published: number | null; out_of_order: boolean };
// Detail shape returned by GET /signals/{id}.
export type Signal = SignalRow & { news_event: NewsEvent | null; market_snapshot: MarketSnapshot | null; timing: TimingStage[] };
// Feed shape returned by GET /signals (mirrors SIGNAL_SUMMARY_COLUMNS).
export type SignalSummary = Omit<SignalRow, "analysis"> & {
  news_event: Pick<NewsEvent, "id" | "provider" | "ticker" | "title" | "published_at"> | null;
  market_snapshot: Pick<MarketSnapshot, "id" | "price" | "volume" | "relative_volume" | "captured_at"> | null;
};
export const isSignalDetail = (signal: Signal | SignalSummary): signal is Signal => "analysis" in signal;
