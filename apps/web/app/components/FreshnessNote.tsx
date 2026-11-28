import { describeFreshness, type Section } from "@/lib/sections";
import { POLL_INTERVAL_MS } from "@/lib/polling";

const tone = { loading: "text-gray-600", current: "text-gray-600", stale: "text-amber-700", failed: "text-red-700" };

export default function FreshnessNote({ section, now }: { section: Section<unknown>; now: number }) {
  const { state, label } = describeFreshness(section, now, POLL_INTERVAL_MS);
  return <p className={"text-xs " + tone[state]} role="status">{label}</p>;
}
