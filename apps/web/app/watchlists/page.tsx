"use client";
import Link from "next/link";
import type { FormEvent } from "react";
import { addTicker, createWatchlist, deleteWatchlist, removeTicker, renameWatchlist, type Watchlist } from "@/lib/api/watchlists";
import { useWatchlists, type Watchlists } from "@/lib/useWatchlists";

const FIELD = "block min-h-11 rounded border bg-[var(--background)] px-2", BUTTON = "min-h-11 rounded border px-4";

// One text field with a button. It empties only after the change was saved.
function TextForm({ label, button, submit, ...input }: { label: string; button: string; submit: (value: string) => Promise<boolean>; maxLength: number; className?: string; defaultValue?: string; pattern?: string; title?: string }) {
  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    if (await submit(String(new FormData(form).get("value")).trim())) form.reset();
  }
  return <form onSubmit={send} className="flex flex-wrap items-end gap-3 text-sm">
    <label>{label}<input {...input} className={FIELD + " " + (input.className ?? "")} name="value" required autoComplete="off" /></label>
    <button className={BUTTON}>{button}</button>
  </form>;
}

function ListCard({ list, change }: { list: Watchlist; change: Watchlists["change"] }) {
  return <section className="space-y-4 rounded border border-gray-300 p-5 dark:border-gray-700" aria-labelledby={"list-" + list.id}>
    <h2 id={"list-" + list.id} className="text-xl font-semibold [overflow-wrap:anywhere]">{list.name}</h2>
    {list.tickers.length === 0 ? <p>This list is empty. Add your first symbol below, or choose “+ Watch” next to a signal.</p> : <>
      <ul className="flex flex-wrap gap-2">{list.tickers.map(ticker => <li key={ticker} className="flex items-center gap-2 rounded border pl-3">
        <Link className="underline" href={"/signals?ticker=" + encodeURIComponent(ticker)}>{ticker}</Link>
        <button className="min-h-11 min-w-11" aria-label={"Remove " + ticker + " from " + list.name} onClick={() => change(() => removeTicker(list.id, ticker))}>×</button></li>)}</ul>
      <p><Link className="inline-flex min-h-11 items-center text-blue-600 underline dark:text-blue-400" href={"/signals?watchlist=" + list.id}>Show signals for this list</Link></p></>}
    <TextForm label="Symbol" button="Add" maxLength={15} className="w-28 uppercase" pattern="\s*[A-Za-z][A-Za-z0-9.\-]*\s*" title="A symbol such as AAPL or BRK.B" submit={value => change(() => addTicker(list.id, value))} />
    <details className="text-sm"><summary className="flex min-h-11 cursor-pointer items-center underline">Rename or delete</summary>
      <div className="space-y-4 pt-2">
        <TextForm key={list.name} label="New name" button="Rename" maxLength={60} defaultValue={list.name} submit={value => change(() => renameWatchlist(list.id, value))} />
        <button className={BUTTON + " border-red-700 text-red-700 dark:border-red-400 dark:text-red-400"}
          onClick={() => { if (window.confirm("Delete the watchlist “" + list.name + "”? This cannot be undone.")) void change(() => deleteWatchlist(list.id)); }}>Delete list</button>
      </div></details>
  </section>;
}

export default function WatchlistsPage() {
  const { lists, hasAccount, error, change } = useWatchlists();
  return <main className="mx-auto w-full max-w-4xl space-y-5 p-6">
    <h1 className="text-3xl font-bold">Watchlists</h1>
    {error && <p role="alert" className="rounded border border-amber-500 p-3">{error}</p>}
    {hasAccount === false ? <p>Watchlists need your own account. The shared login cannot save anything. <Link className="underline" href="/sign-in">Sign in with an account</Link>.</p>
      : !lists ? !error && <p role="status">Loading…</p> : <>
        {lists.length === 0 && <p>You have no watchlists. Create one, then add the first symbol you want to follow.</p>}
        {lists.map(list => <ListCard key={list.id} list={list} change={change} />)}
        <TextForm label="New watchlist" button="Create" maxLength={60} submit={value => change(() => createWatchlist(value))} />
      </>}
  </main>;
}
