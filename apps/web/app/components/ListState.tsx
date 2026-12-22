import type { Section } from "@/lib/sections";
import FreshnessNote from "./FreshnessNote";

// Loading, failed, stale and empty, each in its own words.
export default function ListState({ section, isEmpty, now, busy, refresh, empty, children }: { section: Section<unknown>; isEmpty: boolean; now: number;
  busy: boolean; refresh: () => void; empty: React.ReactNode; children: React.ReactNode }) {
  return <>
    <div className="flex flex-wrap items-center gap-4">
      <button className="min-h-11 rounded border px-4 disabled:opacity-40" disabled={busy} onClick={refresh}>Refresh</button>
      <FreshnessNote section={section} now={now} />
    </div>
    {section.error && <p role="alert" className="rounded border border-amber-500 bg-amber-50 p-3 text-sm text-amber-950 dark:bg-amber-950 dark:text-amber-50">
      {section.error.includes("(422)") ? "This address has a filter that is not valid. Change or clear the filters."
        : (section.value ? "The last refresh failed. This is the last list that loaded." : "The list could not be loaded.") + " Trying again automatically while this tab is open."}</p>}
    {isEmpty ? <p>{empty}</p> : children}
  </>;
}
