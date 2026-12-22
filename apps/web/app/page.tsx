"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { getReady } from "@/lib/api/health";
import { applyResult, emptySection, type Section } from "@/lib/sections";
import { getSignals } from "@/lib/api/signals";
import { getNews } from "@/lib/api/news";
import type { SignalSummary } from "@/lib/types/Signal";
import type { NewsEvent } from "@/lib/types/NewsEvent";
import SignalCard from "./components/SignalCard";
import NewsCard from "./components/NewsCard";
import FreshnessNote from "./components/FreshnessNote";
import DegradedBanner from "./components/DegradedBanner";
import { startPolling } from "@/lib/poller";
import { POLL_INTERVAL_MS, POLL_INTERVAL_SECONDS } from "@/lib/polling";

export default function Home() {
  const [signals, setSignals] = useState<Section<SignalSummary[]>>(emptySection);
  const [news, setNews] = useState<Section<NewsEvent[]>>(emptySection);
  const [health, setHealth] = useState<Section<{status: string; database: string}>>(emptySection);
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [checkedAt, setCheckedAt] = useState(0);
  useEffect(() => {
    let active = true;
    async function load(signal: AbortSignal) {
      // Each feed loads independently; one failure leaves the others usable.
      const [signalResult, newsResult, healthResult] = await Promise.allSettled([getSignals(offset, signal), getNews(offset, signal), getReady(signal)]);
      if (!active) return;
      const now = Date.now();
      setSignals(previous => applyResult(previous, signalResult, now));
      setNews(previous => applyResult(previous, newsResult, now));
      setHealth(previous => applyResult(previous, healthResult, now));
      setCheckedAt(now);
      setLoading(false);
    }
    const stop = startPolling(load, POLL_INTERVAL_MS);
    return () => { active = false; stop(); };
  }, [offset, revision]);
  function navigate(next: number) {
    setLoading(true); setSignals(emptySection()); setNews(emptySection()); setOffset(next);
  }
  const failures = [health.error && "API readiness: " + health.error, signals.error && "Signals: " + signals.error,
    news.error && "News: " + news.error].filter(Boolean) as string[];
  return <main className="mx-auto w-full max-w-6xl space-y-6 p-6">
    <header className="flex flex-wrap items-center justify-between gap-4">
      <div><h1 className="text-3xl font-bold">Horizon 2.0</h1><p>News-driven research and paper trading</p></div>
      <button className="rounded border px-4 py-2" disabled={loading} onClick={() => { setLoading(true); setRevision(revision + 1); }}>Refresh</button>
    </header>
    <Link className="mr-5 inline-block text-blue-600 underline" href="/performance">Performance</Link>
    <Link className="inline-block text-blue-600 underline" href="/portfolio">Paper portfolio, positions and trade history</Link>
    <p className="text-sm"><Link className="text-blue-600 underline" href="/sample">Public sample</Link>, which you can share without a login</p>
    <p className="text-sm">API: {health.error ? (health.error.includes("503") ? "Database unavailable" : "Unreachable") : health.value ? "Ready" : "Connecting"} · Updates every {POLL_INTERVAL_SECONDS} seconds · Page {offset / 20 + 1}</p>
    {loading && <p role="status">Loading dashboard…</p>}
    <DegradedBanner failures={failures} busy={loading} retry={() => { setLoading(true); setRevision(revision + 1); }} />
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="space-y-4"><h2 className="text-2xl font-semibold">Signals</h2>
        <FreshnessNote section={signals} now={checkedAt} />
        {signals.value?.map(signal => <SignalCard key={signal.id} signal={signal} />)}
        {signals.value?.length === 0 && <p>No signals on this page. Processed news with market snapshots will appear here.</p>}
      </section>
      <section className="space-y-4"><h2 className="text-2xl font-semibold">News events</h2>
        <FreshnessNote section={news} now={checkedAt} />
        {news.value?.map(news => <NewsCard key={news.id} news={news} />)}
        {news.value?.length === 0 && <p>No news on this page. Start the news worker to receive articles.</p>}
      </section>
    </div>
    <nav className="flex gap-4" aria-label="Feed pages">
      <button className="rounded border px-4 py-2 disabled:opacity-40" disabled={loading || offset === 0} onClick={() => navigate(offset - 20)}>Previous</button>
      <button className="rounded border px-4 py-2 disabled:opacity-40" disabled={loading || ((signals.value?.length ?? 0) < 20 && (news.value?.length ?? 0) < 20)} onClick={() => navigate(offset + 20)}>Next</button>
    </nav>
  </main>;
}
