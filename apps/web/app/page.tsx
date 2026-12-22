"use client";
import { useCallback, useState } from "react";
import { getSignals } from "@/lib/api/signals";
import { usePolled } from "@/lib/usePolled";
import ListState from "@/app/components/ListState";
import SignalCard from "@/app/components/SignalCard";

export default function SignalsPage() {
  const [offset, setOffset] = useState(0);
  const { section, checkedAt, busy, refresh } = usePolled(useCallback((signal: AbortSignal) => getSignals(offset, signal), [offset]));
  return <main className="mx-auto w-full max-w-4xl space-y-5 p-6">
    <h1 className="text-3xl font-bold">Signals</h1>
    <ListState section={section} now={checkedAt} busy={busy} refresh={refresh} empty="No signals here yet. They appear once news has been scored.">
      <div className="space-y-4">{section.value?.map(signal => <SignalCard key={signal.id} signal={signal} />)}</div>
    </ListState>
    <nav className="flex gap-4" aria-label="Signal pages">
      <button className="min-h-11 rounded border px-4 disabled:opacity-40" disabled={busy || offset === 0} onClick={() => setOffset(offset - 20)}>Newer</button>
      <button className="min-h-11 rounded border px-4 disabled:opacity-40" disabled={busy || (section.value?.length ?? 0) < 20} onClick={() => setOffset(offset + 20)}>Older</button>
    </nav>
  </main>;
}
