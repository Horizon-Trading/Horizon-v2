import type { ReactNode } from "react";
import type { NewsEvent } from "@/lib/types/NewsEvent";
import { categoryName } from "@/lib/signalList";

type CardFields = Pick<NewsEvent, "provider" | "title" | "url" | "summary" | "event_type" | "source" | "published_at" | "recovered" | "ingestion_latency_seconds">
  & Partial<Pick<NewsEvent, "snapshot_error" | "snapshot_attempts">>;

export default function NewsCard({ news, children }: { news: CardFields; children?: ReactNode }) {
  return <article className="space-y-2 rounded-lg border border-gray-300 p-4">
    <p className="text-sm">{categoryName(news.event_type)} · {news.provider === "seed" ? "Demo seed" : news.provider === "sample" ? "Synthetic sample" : news.source ?? news.provider}</p>
    <h3 className="font-semibold">{news.title}</h3>
    <p className="text-sm">{news.summary ?? "No summary available"}</p>
    <p className="text-xs">Published {new Date(news.published_at).toLocaleString()} · Ingestion latency: {news.ingestion_latency_seconds == null ? "Unavailable" : news.ingestion_latency_seconds.toFixed(1) + "s"}{(news.ingestion_latency_seconds ?? 0) < 0 && " (received before publication; a clock may be wrong)"}</p>
    {news.recovered && <p className="text-sm">Recovered after a feed gap. Not eligible for paper trading.</p>}
    {news.snapshot_error && <p className="text-sm">Snapshot unavailable · attempts {news.snapshot_attempts}/5</p>}
    {/^https?:\/\//i.test(news.url) && <a className="text-blue-600 underline" href={news.url} target="_blank" rel="noreferrer">Read source article</a>}
    {children}
  </article>;
}
