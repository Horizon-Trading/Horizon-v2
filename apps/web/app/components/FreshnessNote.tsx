import { describeFreshness, type Section } from "@/lib/sections";
import { POLL_INTERVAL_MS } from "@/lib/polling";

const tone = { loading: "opacity-70", current: "opacity-70", stale: "text-amber-700 dark:text-amber-300", failed: "text-red-700 dark:text-red-300" };

export default function FreshnessNote({ section, now }: { section: Section<unknown>; now: number }) {
  const { state, label } = describeFreshness(section, now, POLL_INTERVAL_MS);
  return <p className={"text-xs " + tone[state]} role="status">{label}</p>;
}
