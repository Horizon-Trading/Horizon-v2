import type { Comparable } from "@/lib/types/Signal";
import { describeComparable } from "@/lib/explain";

// Left out entirely when there is nothing sound to compare with.
export default function ComparableSignals({ comparable }: { comparable: Comparable | null | undefined }) {
  if (!comparable) return null;
  const { group, result, warning } = describeComparable(comparable);
  return <div className="space-y-3"><h3 className="text-xl font-semibold">Earlier signals of this kind: {comparable.signals}</h3>
    <p className="text-sm">{group}</p>
    {result && <p>{result}</p>}
    {warning && <p className="rounded border border-amber-500 p-3 text-sm"><strong>Small sample.</strong> {warning}</p>}
  </div>;
}
