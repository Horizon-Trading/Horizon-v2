"use client";
import { Suspense, useCallback, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { getSignals } from "@/lib/api/signals";
import { listQuery, mergePage } from "@/lib/signalList";
import { usePolled } from "@/lib/usePolled";
import ListState from "@/app/components/ListState";
import SignalFilters from "@/app/components/SignalFilters";
import SignalList from "@/app/components/SignalList";

function Signals() {
  const params = useSearchParams();
  const query = listQuery(params);
  const [opened, setOpened] = useState(0);  // changes when the reader asks for the new signals
  // eslint-disable-next-line react-hooks/exhaustive-deps -- `opened` starts the list again
  const load = useCallback((signal: AbortSignal) => getSignals(query, signal), [query, opened]);
  const { section, checkedAt, busy, refresh } = usePolled(load, mergePage);
  const page = section.value, cursor = params.get("cursor");
  return <>
    <SignalFilters params={params} />
    <p className="text-sm">Days are New York days. The score ranks signals; it is not a chance of profit.</p>
    <ListState section={section} isEmpty={page?.rows.length === 0} now={checkedAt} busy={busy} refresh={refresh}
      empty={cursor ? "No older signals." : query ? "No signals match these filters." : "No signals yet. They appear once news has been scored."}>
      {/* Fixed height, so that this message never moves the list. */}
      <div className="h-11" role="status">{!!page?.newCount && !cursor && <button className="min-h-11 rounded border border-blue-600 px-4"
        onClick={() => { setOpened(opened + 1); window.scrollTo({ top: 0 }); }}>Show {page.newCount} new</button>}</div>
      {page && <SignalList signals={page.rows} now={checkedAt} />}
    </ListState>
    <nav className="flex gap-5" aria-label="Signal pages">
      {cursor && <Link className="flex min-h-11 items-center underline" href={"/" + listQuery(params, { cursor: "" })}>Newest</Link>}
      {page?.nextCursor && <Link className="flex min-h-11 items-center underline" href={"/" + listQuery(params, { cursor: page.nextCursor })}>Older</Link>}
    </nav>
  </>;
}

export default function SignalsPage() {
  return <main className="mx-auto w-full max-w-5xl space-y-5 p-6">
    <h1 className="text-3xl font-bold">Signals</h1>
    <Suspense fallback={<p role="status">Loading…</p>}><Signals /></Suspense>
  </main>;
}
