import type { Signal } from "@/lib/types/Signal";
import { describePrediction } from "@/lib/prediction";

export default function OriginalPrediction({ signal }: { signal: Signal }) {
  const { rows, note } = describePrediction(signal);
  return <section className="space-y-3"><h3 className="text-xl font-semibold">First recorded prediction</h3>
    <p className="text-sm">{note}</p>
    {rows.length > 0 && <dl className="grid gap-3 sm:grid-cols-2">{rows.map(([name, value]) =>
      <div key={name}><dt className="text-sm">{name}</dt><dd className="font-medium [overflow-wrap:anywhere]">{value}</dd></div>)}</dl>}
  </section>;
}
