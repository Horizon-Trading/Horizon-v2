"use client";
import { useEffect, useState } from "react";
import { getSample } from "@/lib/api/sample";
import { isAbort } from "@/lib/api/client";
import SignalList from "@/app/components/SignalList";
import SampleNotice from "@/app/components/SampleNotice";
import SampleOutcome from "@/app/components/SampleOutcome";

export default function SamplePage() {
  const [sample, setSample] = useState<Awaited<ReturnType<typeof getSample>> | null>(null);
  const [now] = useState(() => Date.now());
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
      : <><SignalList signals={sample.signals} now={now} basePath="/sample/signals/" />
        {sample.trades.map(trade => <SampleOutcome key={trade.signal_id} trade={trade} />)}</>}
  </main>;
}
