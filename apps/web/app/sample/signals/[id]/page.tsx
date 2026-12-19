"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { getSampleSignal } from "@/lib/api/sample";
import { isAbort } from "@/lib/api/client";
import SignalCard from "@/app/components/SignalCard";
import SignalTiming from "@/app/components/SignalTiming";
import QuantResults from "@/app/components/QuantResults";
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
    <Link className="text-blue-600 underline" href="/sample">Back to sample</Link>
    <h1 className="text-2xl font-bold">Sample signal</h1>
    <SampleNotice />
    {error ? <p role="alert">{error === "Not found" ? "This sample signal does not exist." : "The signal could not be loaded: " + error + ". Reload the page to try again."}</p>
      : !detail ? <p role="status">Loading signal…</p> : <>
        <SignalCard signal={detail.signal} basePath="/sample/signals/" />
        <section className="space-y-3"><h2 className="text-xl font-semibold">Simulated outcome</h2><SampleOutcome trade={detail.trades[0]} /></section>
        <SignalTiming timing={detail.signal.timing} />
        <QuantResults signal={detail.signal} />
      </>}
  </main>;
}
