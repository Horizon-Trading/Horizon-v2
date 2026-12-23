"use client";
import Link from "next/link";
import { useEffect, useState, useSyncExternalStore } from "react";
import { getSession } from "@/lib/api/session";
import type { Session } from "@/lib/session";
import { accountChoice, chooseForAccount, subscribe } from "@/lib/usage";

function UsageChoice() {
  const allowed = useSyncExternalStore(subscribe, accountChoice, () => undefined);
  const [error, setError] = useState("");
  return <section className="space-y-2">
    <h2 className="text-xl font-semibold">Usage</h2>
    <label className="flex min-h-11 items-center gap-3"><input type="checkbox" checked={allowed === true} disabled={allowed === undefined}
      onChange={event => { setError(""); chooseForAccount(event.target.checked).catch(() => setError("Your choice was not saved. Try again.")); }} />
      Count my visits, opened signals and new watchlists</label>
    <p className="text-sm">This helps to see whether the beta is useful. We do not record which symbols, signals or stories. Turning it off deletes what was recorded.</p>
    <p role="alert">{error}</p>
  </section>;
}

export default function AccountPage() {
  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    getSession(controller.signal).then(setSession).catch(() => { if (!controller.signal.aborted) setError("Your account could not be loaded. Reload the page to try again."); });
    return () => controller.abort();
  }, []);
  return <main className="mx-auto w-full max-w-2xl space-y-6 p-6">
    <h1 className="text-3xl font-bold">Account</h1>
    {error ? <p role="alert">{error}</p> : !session ? <p role="status">Loading…</p>
      : !session.has_account ? <p>This login has no account of its own. <Link className="underline" href="/sign-in">Sign in with an account</Link>.</p> : <>
        <p>Signed in as <strong className="[overflow-wrap:anywhere]">{session.email}</strong>.</p>
        <UsageChoice />
        <p><Link className="inline-flex min-h-11 items-center text-blue-600 underline dark:text-blue-400" href="/feedback">Tell us how Horizon works for you</Link></p>
      </>}
  </main>;
}
