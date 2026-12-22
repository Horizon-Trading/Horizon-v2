"use client";
import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { getSample } from "@/lib/api/sample";
import { isAbort } from "@/lib/api/client";
import SignalList from "@/app/components/SignalList";
import ArticleCard from "@/app/components/ArticleCard";
import { useRememberList } from "@/app/components/BackLink";
import SampleNotice from "@/app/components/SampleNotice";
import SampleOutcome from "@/app/components/SampleOutcome";

function Sample() {
  const params = useSearchParams(), ticker = params.get("ticker");
  useRememberList("/sample" + (ticker ? "?ticker=" + encodeURIComponent(ticker) : ""), true);
  const [sample, setSample] = useState<Awaited<ReturnType<typeof getSample>> | null>(null);
  const [now] = useState(() => Date.now());
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    getSample(controller.signal).then(setSample)
      .catch(err => { if (!isAbort(err)) setError(err instanceof Error ? err.message : "Unable to load the sample"); });
    return () => controller.abort();
  }, []);
  if (error) return <p role="alert">The sample could not be loaded: {error}. Reload the page to try again.</p>;
  if (!sample) return <p role="status">Loading sample…</p>;
  const signals = sample.signals.filter(signal => !ticker || signal.ticker === ticker);
  return <>
    {ticker ? <p><Link className="text-blue-600 underline dark:text-blue-400" href="/sample">Show the whole sample</Link></p> : <section className="space-y-3"><h2 className="text-xl font-semibold">News</h2>
      <p>One article affected two companies. Horizon scored each one separately, traded the first on paper and skipped the second.</p>
      <ArticleCard article={sample.article} listPath="/sample" /></section>}
    <section className="space-y-3"><h2 className="text-xl font-semibold">{ticker ? "Signals for " + ticker : "Signals"}</h2>
      {signals.length ? <SignalList signals={signals} now={now} basePath="/sample/signals/" /> : <p>The sample has no signals for {ticker}.</p>}
      {sample.trades.filter(trade => signals.some(signal => signal.id === trade.signal_id)).map(trade => <SampleOutcome key={trade.signal_id} trade={trade} />)}
    </section>
  </>;
}

export default function SamplePage() {
  return <main className="mx-auto w-full max-w-4xl space-y-6 p-6">
    <h1 className="text-3xl font-bold">Horizon sample</h1>
    <SampleNotice />
    <Suspense fallback={<p role="status">Loading sample…</p>}><Sample /></Suspense>
  </main>;
}
