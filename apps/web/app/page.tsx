"use client";
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { getSignals } from "@/lib/api/signals";
import { mergeBy } from "@/lib/feed";
import { listQuery } from "@/lib/signalList";
import type { SignalSummary } from "@/lib/types/Signal";
import Feed from "@/app/components/Feed";
import SignalFilters from "@/app/components/SignalFilters";
import SignalList from "@/app/components/SignalList";

const merge = mergeBy<SignalSummary>(signal => signal.created_at);

function Signals() {
  const params = useSearchParams(), ticker = params.get("ticker")?.toUpperCase();
  return <>
    <h1 className="text-3xl font-bold">{ticker ? "Signals for " + ticker : "Signals"}</h1>
    <SignalFilters params={params} />
    <p className="text-sm">Newest first. Days are New York days. The score ranks signals; it is not a chance of profit.</p>
    <Feed path="/" params={params} fetchPage={getSignals} merge={merge}
      empty={listQuery(params) ? "No signals match these filters." : "No signals yet. They appear once news has been scored."}>
      {(signals, now) => <SignalList signals={signals} now={now} />}
    </Feed>
  </>;
}

export default function SignalsPage() {
  return <main className="mx-auto w-full max-w-5xl space-y-5 p-6">
    <Suspense fallback={<p role="status">Loading…</p>}><Signals /></Suspense>
  </main>;
}
