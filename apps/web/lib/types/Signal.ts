import type { Database } from "@/types/database.types";
import type { NewsEvent } from "./NewsEvent";
import type { MarketSnapshot } from "./MarketSnapshot";
type SignalRow = Database["public"]["Tables"]["signals"]["Row"];
// Detail shape returned by GET /signals/{id}.
export type Signal = SignalRow & { news_event: NewsEvent | null; market_snapshot: MarketSnapshot | null };
// Feed shape returned by GET /signals (mirrors SIGNAL_SUMMARY_COLUMNS).
export type SignalSummary = Omit<SignalRow, "analysis"> & {
  news_event: Pick<NewsEvent, "id" | "provider" | "ticker" | "title" | "published_at"> | null;
  market_snapshot: Pick<MarketSnapshot, "id" | "price" | "volume" | "relative_volume" | "captured_at"> | null;
};
export const isSignalDetail = (signal: Signal | SignalSummary): signal is Signal => "analysis" in signal;
