import { getReply, type Reply } from "./client";
import type { FeedPage } from "../feed";
import type { NewsEvent } from "../types/NewsEvent";

// One provider article. `signal_id` is null while a ticker has no signal yet.
export type Article = Pick<NewsEvent, "id" | "provider" | "title" | "url" | "summary" | "event_type" | "source" | "author" | "published_at"
  | "received_at" | "recovered" | "ingestion_latency_seconds"> & { tickers: { ticker: string; signal_id: string | null }[] };

export async function getArticles(query: string, signal?: AbortSignal): Promise<Reply<FeedPage<Article>>> {
  const reply = await getReply<Article[]>("/news/articles?limit=20" + query.replace("?", "&"), signal);
  return { ...reply, value: { rows: reply.value, nextCursor: reply.nextCursor, newCount: 0 } };
}
