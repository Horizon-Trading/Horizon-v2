"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { FormEvent } from "react";
import type { Watchlist } from "@/lib/api/watchlists";
import { listQuery } from "@/lib/signalList";

const FIELD = "block min-h-11 rounded border bg-[var(--background)] px-2";

export default function SignalFilters({ params, lists }: { lists: Watchlist[] | null; params: { get: (name: string) => string | null } }) {
  const router = useRouter();
  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    // A new filter starts from the newest signal again.
    router.push("/signals" + listQuery({ get: name => String(form.get(name) ?? "") }));
  }
  const value = (name: string) => params.get(name) ?? "";
  // The key resets the fields when the address changes, such as on Back.
  return <form key={(lists?.length ?? 0) + listQuery(params, { cursor: "" })} onSubmit={apply} className="flex flex-wrap items-end gap-4 text-sm">
    {lists && lists.length > 0 && <label>Watchlist<select className={FIELD + " max-w-48"} name="watchlist" defaultValue={value("watchlist")}><option value="">Any</option>
      {lists.map(list => <option key={list.id} value={list.id}>{list.name}</option>)}</select></label>}
    <label>Symbol<input className={FIELD + " w-28 uppercase"} name="ticker" defaultValue={value("ticker")} maxLength={15} autoComplete="off" autoCapitalize="characters" /></label>
    <label>Direction<select className={FIELD} name="direction" defaultValue={value("direction")}><option value="">Any</option><option value="long">Long</option><option value="watch">Watch</option></select></label>
    <label>Lowest score<input className={FIELD + " w-24"} name="min_score" type="number" min={0} max={100} step="any" defaultValue={value("min_score")} /></label>
    <label>From<input className={FIELD} name="from" type="date" defaultValue={value("from")} /></label>
    <label>To<input className={FIELD} name="to" type="date" defaultValue={value("to")} /></label>
    <button className="min-h-11 rounded border px-4 font-semibold">Apply</button>
    {listQuery(params) && <Link className="flex min-h-11 items-center underline" href="/signals">Clear</Link>}
  </form>;
}
