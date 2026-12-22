"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { isAbort } from "@/lib/api/client";
import { getSamplePerformance, type PerformanceView } from "@/lib/api/performance";
import PerformanceReport from "@/app/components/PerformanceReport";

export default function SamplePerformancePage() {
  const [view, setView] = useState<PerformanceView | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    getSamplePerformance(controller.signal).then(setView)
      .catch(err => { if (!isAbort(err)) setError(err instanceof Error ? err.message : "Unable to load the sample"); });
    return () => controller.abort();
  }, []);
  return <main className="mx-auto w-full max-w-4xl space-y-6 p-6">
    <Link href="/sample" className="text-blue-600 underline">Back to the sample</Link>
    <h1 className="text-3xl font-bold">Sample performance</h1>
    <p role="note" className="rounded border border-blue-500 bg-blue-50 p-3 text-sm text-blue-950 dark:bg-blue-950 dark:text-blue-50"><strong>Simulated data.</strong> The account, companies, fund and prices are invented. This page shows how results are presented, not how Horizon has performed.</p>
    {error ? <p role="alert">The sample could not be loaded: {error}. Reload the page to try again.</p>
      : !view ? <p role="status">Loading sample…</p> : <PerformanceReport view={view} simulated signalPath="/sample/signals/" />}
  </main>;
}
