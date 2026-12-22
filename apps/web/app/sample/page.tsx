"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { getSample } from "@/lib/api/sample";
import { isAbort } from "@/lib/api/client";
import SignalCard from "@/app/components/SignalCard";
import SampleNotice from "@/app/components/SampleNotice";
import SampleOutcome from "@/app/components/SampleOutcome";

export default function SamplePage() {
  const [sample, setSample] = useState<Awaited<ReturnType<typeof getSample>> | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    getSample(controller.signal).then(setSample)
      .catch(err => { if (!isAbort(err)) setError(err instanceof Error ? err.message : "Unable to load the sample"); });
    return () => controller.abort();
  }, []);
  return <main className="mx-auto w-full max-w-4xl space-y-6 p-6">
    <h1 className="text-3xl font-bold">Horizon sample</h1>
    <SampleNotice />
    <p>One article affected two tickers. Horizon scored each one separately, traded the first on paper and skipped the second.</p>
    {error ? <p role="alert">The sample could not be loaded: {error}. Reload the page to try again.</p>
      : !sample ? <p role="status">Loading sample…</p>
      : sample.signals.map(signal => <section key={signal.id} className="space-y-3">
          <SignalCard signal={signal} basePath="/sample/signals/" />
          <SampleOutcome trade={sample.trades.find(trade => trade.signal_id === signal.id)} />
        </section>)}
    <Link className="text-blue-600 underline" href="/sample/performance">Sample performance page</Link>
    <Link className="text-blue-600 underline" href="/" prefetch={false}>Private dashboard (sign-in required)</Link>
  </main>;
}
