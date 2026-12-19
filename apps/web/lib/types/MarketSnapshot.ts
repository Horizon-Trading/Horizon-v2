import type { Database } from "@/types/database.types";
type SnapshotRow = Database["public"]["Tables"]["market_snapshots"]["Row"];
// Mirrors SNAPSHOT_COLUMNS in apps/api/src/domain.py.
export type MarketSnapshot = Pick<SnapshotRow, "id" | "news_event_id" | "ticker" | "price" | "volume" | "relative_volume"
  | "market_cap" | "float_shares" | "captured_at" | "available_at" | "price_observed_at" | "price_change" | "market_adjusted_return"
  | "volatility" | "feature_data">;
