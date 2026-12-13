import { POLL_INTERVAL_SECONDS } from "@/lib/polling";

// One explanation for partial outages: what failed, that visible data may be
// old, and that the page keeps retrying on its own.
export default function DegradedBanner({ failures, retry, busy }: { failures: string[]; retry: () => void; busy?: boolean }) {
  if (failures.length === 0) return null;
  return <div role="alert" className="space-y-2 rounded border border-amber-500 bg-amber-50 p-3 text-sm text-amber-950 dark:bg-amber-950 dark:text-amber-50">
    <p className="font-semibold">Some data could not be refreshed</p>
    <ul className="list-disc pl-5">{failures.map(failure => <li key={failure}>{failure}</li>)}</ul>
    <p>Sections below keep their last loaded data and show its age. Retrying automatically every {POLL_INTERVAL_SECONDS} seconds while this tab is visible.</p>
    <button className="rounded border px-3 py-1 disabled:opacity-40" disabled={busy} onClick={retry}>Retry now</button>
  </div>;
}
