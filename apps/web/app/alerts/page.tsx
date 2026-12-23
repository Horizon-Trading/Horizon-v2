"use client";
import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { describeAlerts, readAlertForm } from "@/lib/alertForm";
import { getAlertPreferences, saveAlertPreferences, type AlertPreferences } from "@/lib/api/alerts";
import { isAbort } from "@/lib/api/client";
import { useWatchlists } from "@/lib/useWatchlists";

const FIELD = "mt-1 block min-h-11 rounded border bg-[var(--background)] px-2", CHECK = "flex min-h-11 items-center gap-3";

export default function AlertsPage() {
  const { lists, hasAccount, error: listError } = useWatchlists();
  const [saved, setSaved] = useState<AlertPreferences | null>(null);
  const [message, setMessage] = useState({ text: "", error: false });
  useEffect(() => {
    if (!hasAccount) return;
    const controller = new AbortController();
    getAlertPreferences(controller.signal).then(setSaved)
      .catch(problem => { if (!isAbort(problem)) setMessage({ text: "Your alert settings could not be loaded. Reload the page to try again.", error: true }); });
    return () => controller.abort();
  }, [hasAccount]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = readAlertForm(new FormData(event.currentTarget));
    if (typeof values === "string") return setMessage({ text: values, error: true });
    try {
      setSaved(await saveAlertPreferences(values));
      setMessage({ text: "Saved.", error: false });
    } catch (problem) {
      setMessage({ text: problem instanceof Error ? problem.message : "The settings were not saved", error: true });
    }
  }

  const problem = listError || (message.error ? message.text : "");
  // Until the first save, suggest the time zone of this device.
  const zone = saved?.time_zone ?? (Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC");
  const zones = [...new Set([zone, "UTC", ...Intl.supportedValuesOf("timeZone")])];
  return <main className="mx-auto w-full max-w-2xl space-y-5 p-6">
    <h1 className="text-3xl font-bold">Alerts</h1>
    <p>Get a message when a new signal matches. Email delivery is still a test: nothing is sent to a real address yet.</p>
    {problem && <p role="alert" className="rounded border border-amber-500 p-3">{problem}</p>}
    {hasAccount === false ? <p>Alerts need your own account. <Link className="underline" href="/sign-in">Sign in with an account</Link>.</p>
      : !lists || !saved ? !problem && <p role="status">Loading…</p> : <form onSubmit={save} className="space-y-5">
        <p className="font-semibold">{describeAlerts(saved, lists.find(list => list.id === saved.watchlist_id)?.name)}</p>
        <div>
          <label className={CHECK}><input type="checkbox" name="enabled" defaultChecked={saved.enabled} />Send me alerts</label>
          <label className={CHECK}><input type="checkbox" name="paused" defaultChecked={saved.paused} />Pause for now, and keep these settings</label>
        </div>
        <label className="block">Watchlist<select className={FIELD + " max-w-full"} name="watchlist_id" defaultValue={saved.watchlist_id ?? ""}><option value="">None</option>
          {lists.map(list => <option key={list.id} value={list.id}>{list.name}</option>)}</select></label>
        {lists.length === 0 && <p><Link className="underline" href="/watchlists">Create a watchlist</Link> first.</p>}
        <label className="block">Lowest score (0 to 100)<input className={FIELD + " w-28"} name="min_score" type="number" min={0} max={100} step="any" required defaultValue={saved.min_score} /></label>
        <label className="block">Direction<select className={FIELD} name="direction" defaultValue={saved.direction ?? ""}><option value="">Long and watch</option><option value="long">Long only</option><option value="watch">Watch only</option></select></label>
        <fieldset className="space-y-3 rounded border p-4"><legend className="px-1">Quiet hours (optional)</legend>
          <div className="flex flex-wrap gap-4">
            <label>From<input className={FIELD} name="quiet_start" type="time" defaultValue={saved.quiet_start?.slice(0, 5) ?? ""} /></label>
            <label>Until<input className={FIELD} name="quiet_end" type="time" defaultValue={saved.quiet_end?.slice(0, 5) ?? ""} /></label>
          </div>
          <label className="block">Time zone<select className={FIELD + " max-w-full"} name="time_zone" defaultValue={zone}>{zones.map(name => <option key={name}>{name}</option>)}</select></label>
          <p className="text-sm">The period may run past midnight. Alerts in quiet hours are dropped, not sent later.</p>
        </fieldset>
        <button className="min-h-11 rounded border px-5 font-semibold">Save</button>
        <p role="status">{message.error ? "" : message.text}</p>
      </form>}
  </main>;
}
