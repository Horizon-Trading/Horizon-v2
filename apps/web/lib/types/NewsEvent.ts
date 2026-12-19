import type { Database } from "@/types/database.types";
type NewsRow = Database["public"]["Tables"]["news_events"]["Row"];
// Mirrors NEWS_COLUMNS in apps/api/src/domain.py.
export type NewsEvent = Pick<NewsRow, "id" | "provider" | "provider_event_id" | "article_id" | "ticker" | "title" | "url"
  | "published_at" | "received_at" | "source" | "author" | "event_type" | "summary" | "recovered" | "created_at"
  | "snapshot_attempts" | "snapshot_error"> & { ingestion_latency_seconds: number | null };
