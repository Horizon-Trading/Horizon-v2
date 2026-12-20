"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { getSignal, getSignalHistory, getSignalTrade } from "@/lib/api/signals";
import { isAbort } from "@/lib/api/client";
import type { Signal } from "@/lib/types/Signal";
import SignalCard from "@/app/components/SignalCard";
import OriginalPrediction from "@/app/components/OriginalPrediction";
import TradeTrace from "@/app/components/TradeTrace";
import SignalTiming from "@/app/components/SignalTiming";
import { versionName } from "@/lib/prediction";
import QuantResults, { object } from "@/app/components/QuantResults";
export default function SignalPage({ params }: { params: Promise<{id: string}> }) {
  const { id } = use(params);
  const [signal, setSignal] = useState<Signal | null>(null);
  const [error, setError] = useState("");
  const [trade, setTrade] = useState<Awaited<ReturnType<typeof getSignalTrade>> | null>(null);
  const [history, setHistory] = useState<Awaited<ReturnType<typeof getSignalHistory>>>([]);
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    Promise.all([getSignal(id, controller.signal), getSignalHistory(id, controller.signal), getSignalTrade(id, controller.signal)])
      .then(([value, revisions, outcome]) => { if (active) { setSignal(value); setHistory(revisions); setTrade(outcome); } })
      .catch(err => { if (active && !isAbort(err)) setError(err instanceof Error ? err.message : "Unable to load signal"); });
    return () => { active = false; controller.abort(); };
  }, [id]);
  return <main className="mx-auto w-full max-w-4xl space-y-6 p-6">
    <Link className="text-blue-600 underline" href="/">Back to dashboard</Link>
    <h1 className="text-2xl font-bold">Signal detail</h1>
    {error ? <p role="alert" className="rounded border border-amber-500 bg-amber-50 p-3 text-amber-950 dark:bg-amber-950 dark:text-amber-50">{error === "Not found" ? "This signal does not exist." : "Signal could not be loaded: " + error + ". Reload the page to try again."}</p> : signal ? <>
      <SignalCard signal={signal} />
      <OriginalPrediction signal={signal} />
      {trade && <TradeTrace trade={trade} />}
      <SignalTiming timing={signal.timing} />
      <QuantResults signal={signal} />
      <section className="space-y-3"><h2 className="text-xl font-semibold">Analysis history</h2>
        <p className="text-sm">Latest 50 recorded changes. Reanalysis does not make the original news or quote fresh.</p>
        <div className="overflow-x-auto"><table className="w-full text-left text-sm">
          <thead><tr><th className="p-2">Recorded</th><th className="p-2">Strategy</th><th className="p-2">Model</th><th className="p-2">Score</th><th className="p-2">Expected return</th></tr></thead>
          <tbody>{history.map(revision => { const row = object(revision.data); return <tr className="border-t" key={revision.id}>
            <td className="p-2">{new Date(revision.recorded_at).toLocaleString()}</td><td className="p-2">{versionName(row.strategy_version)}</td><td className="p-2">{String(row.model_version ?? "Unknown")}</td>
            <td className="p-2">{typeof row.score === "number" ? row.score.toFixed(2) : "Unavailable"}</td><td className="p-2">{typeof row.expected_return === "number" ? (row.expected_return * 100).toFixed(2) + "%" : "Unavailable"}</td>
          </tr>; })}</tbody>
        </table></div>
      </section>
    </> : <p role="status">Loading signal…</p>}
  </main>;
}
