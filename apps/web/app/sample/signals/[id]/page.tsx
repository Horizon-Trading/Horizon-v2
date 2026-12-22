"use client";
import { use, useEffect, useState } from "react";
import BackLink from "@/app/components/BackLink";
import { getSampleSignal } from "@/lib/api/sample";
import { isAbort } from "@/lib/api/client";
import SignalExplanation from "@/app/components/SignalExplanation";
import SampleNotice from "@/app/components/SampleNotice";
import SampleOutcome from "@/app/components/SampleOutcome";

export default function SampleSignalPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [detail, setDetail] = useState<Awaited<ReturnType<typeof getSampleSignal>> | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    getSampleSignal(id, controller.signal).then(setDetail)
      .catch(err => { if (!isAbort(err)) setError(err instanceof Error ? err.message : "Unable to load signal"); });
    return () => controller.abort();
  }, [id]);
  return <main className="mx-auto w-full max-w-4xl space-y-6 p-6">
    <BackLink sample />
    <h1 className="text-2xl font-bold">{detail ? "Sample signal for " + detail.signal.ticker : "Sample signal"}</h1>
    <SampleNotice />
    {error ? <p role="alert">{error === "Not found" ? "This sample signal does not exist." : "The signal could not be loaded: " + error + ". Reload the page to try again."}</p>
      : !detail ? <p role="status">Loading signal…</p>
      : <SignalExplanation signal={detail.signal} fills={detail.trades.flatMap(trade => [
        { side: "buy", at: trade.opened_at, quantity: trade.quantity, price: trade.avg_entry_price },
        { side: "sell", at: trade.closed_at, quantity: trade.quantity, price: trade.avg_exit_price }])} trade={<div className="space-y-3"><h3 className="text-xl font-semibold">Paper trade</h3><SampleOutcome trade={detail.trades[0]} /></div>} />}
  </main>;
}
