"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { isAbort } from "@/lib/api/client";
import { getPerformance, type PerformanceView } from "@/lib/api/performance";
import { periodStart } from "@/lib/performance";
import PerformanceReport from "@/app/components/PerformanceReport";

const PERIODS = [[30, "30 days"], [90, "90 days"], [365, "1 year"]] as const;

export default function PerformancePage() {
  const [filters, setFilters] = useState({ days: 90, version: "" });
  const [view, setView] = useState<PerformanceView | null>(null);
  // The request that last finished; until it is the current one, results are being updated.
  const [settled, setSettled] = useState<{ filters: typeof filters | null; error: string }>({ filters: null, error: "" });
  useEffect(() => {
    const controller = new AbortController();
    getPerformance(periodStart(new Date(), filters.days), filters.version, controller.signal)
      .then(result => { setView(result); setSettled({ filters, error: "" }); })
      .catch(error => { if (!isAbort(error)) setSettled({ filters, error: error instanceof Error ? error.message : "Unable to load results" }); });
    return () => controller.abort();
  }, [filters]);
  const loading = settled.filters !== filters, error = loading ? "" : settled.error;
  const versions = [...new Set([...(view?.report.versions ?? []), filters.version])].filter(Boolean).sort();
  return <main className="mx-auto w-full max-w-4xl space-y-6 p-6">
    <Link href="/" className="text-blue-600 underline">Back to dashboard</Link>
    <h1 className="text-3xl font-bold">Performance</h1>
    <p role="note" className="rounded border border-gray-400 p-3 text-sm"><strong>Paper trading.</strong> These are recorded results of a simulated account. No real money is used. <Link className="text-blue-600 underline" href="/sample/performance">See the invented sample instead</Link></p>
    <div className="flex flex-wrap gap-5">
      <label className="space-x-2"><span>Period</span>
        <select className="rounded border bg-[var(--background)] px-2 py-1" value={filters.days} onChange={event => setFilters({ ...filters, days: Number(event.target.value) })}>
          {PERIODS.map(([days, name]) => <option key={days} value={days}>{name}</option>)}
        </select></label>
      <label className="space-x-2"><span>Strategy version</span>
        <select className="rounded border bg-[var(--background)] px-2 py-1" value={filters.version} onChange={event => setFilters({ ...filters, version: event.target.value })}>
          <option value="">All versions</option>
          {versions.map(version => <option key={version} value={version}>{version === "unversioned" ? "Before versions were recorded" : version}</option>)}
        </select></label>
    </div>
    <p role="status" className="min-h-6 text-sm">{loading ? "Loading results…" : ""}</p>
    {error && <p role="alert">Results could not be loaded: {error}.{view && " The results below are for the earlier choice."} <button className="underline" onClick={() => setFilters({ ...filters })}>Try again</button></p>}
    {view && <div aria-busy={loading} className={loading ? "opacity-50" : ""}><PerformanceReport view={view} simulated={false} signalPath="/signals/" /></div>}
  </main>;
}
