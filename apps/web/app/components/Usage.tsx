"use client";
import { usePathname } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";
import { getSession } from "@/lib/api/session";
import { navigation } from "@/lib/shell";
import { accountChoice, chooseForAccount, chooseForSample, count, loadAccountChoice, sampleChoice, subscribe, type Choice } from "@/lib/usage";

const unknown = (): Choice => undefined;

// Asks once whether usage may be recorded, and records it only after a yes.
export default function Usage() {
  const pathname = usePathname(), { sample, signedOut } = navigation(pathname);
  const area = signedOut ? "none" : sample ? "sample" : "account";
  const allowed = useSyncExternalStore(subscribe, area === "sample" ? sampleChoice : area === "account" ? accountChoice : unknown, unknown);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (area !== "account") return;
    const controller = new AbortController();
    getSession(controller.signal).then(session => session.has_account ? loadAccountChoice(controller.signal) : undefined).catch(() => undefined);
    return () => controller.abort();
  }, [area]);

  useEffect(() => {
    if (!allowed) return;
    if (area === "sample") void count("sample_opened");
    if (area === "account") {
      void count("visit", new Date().toLocaleDateString("en-CA", { timeZone: "America/New_York" }));
      if (/^\/signals\/[^/]+$/.test(pathname)) void count("signal_inspected", pathname);
    }
  }, [allowed, area, pathname]);

  if (allowed !== null || area === "none") return null;
  const choose = (yes: boolean) => {
    if (area === "sample") chooseForSample(yes);
    else chooseForAccount(yes).catch(() => setFailed(true));
  };
  return <aside aria-label="Usage" className="border-b border-gray-300 dark:border-gray-700">
    <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-x-4 px-6 py-2 text-sm">
      <p className="min-w-60 flex-1">{area === "sample" ? "May we count this visit to the sample? It is anonymous."
        : "May we count your visits, opened signals and new watchlists, to see whether the beta is useful? We do not record which symbols or stories."}</p>
      <button className="min-h-11 underline" onClick={() => choose(true)}>Yes, count</button>
      <button className="min-h-11 underline" onClick={() => choose(false)}>No</button>
      {failed && <span role="alert">Your choice was not saved. Try again.</span>}
    </div>
  </aside>;
}
