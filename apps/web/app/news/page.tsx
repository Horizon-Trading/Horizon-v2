"use client";
import { useCallback, useState } from "react";
import { getNews } from "@/lib/api/news";
import { usePolled } from "@/lib/usePolled";
import ListState from "@/app/components/ListState";
import NewsCard from "@/app/components/NewsCard";

export default function NewsPage() {
  const [offset, setOffset] = useState(0);
  const { section, checkedAt, busy, refresh } = usePolled(useCallback((signal: AbortSignal) => getNews(offset, signal), [offset]));
  return <main className="mx-auto w-full max-w-4xl space-y-5 p-6">
    <h1 className="text-3xl font-bold">News</h1>
    <ListState section={section} isEmpty={section.value?.length === 0} now={checkedAt} busy={busy} refresh={refresh} empty="No news here yet. Articles appear when the news worker is running.">
      <div className="space-y-4">{section.value?.map(news => <NewsCard key={news.id} news={news} />)}</div>
    </ListState>
    <nav className="flex gap-4" aria-label="News pages">
      <button className="min-h-11 rounded border px-4 disabled:opacity-40" disabled={busy || offset === 0} onClick={() => setOffset(offset - 20)}>Newer</button>
      <button className="min-h-11 rounded border px-4 disabled:opacity-40" disabled={busy || (section.value?.length ?? 0) < 20} onClick={() => setOffset(offset + 20)}>Older</button>
    </nav>
  </main>;
}
