"use client";
import { useState, type FormEvent } from "react";
import Link from "next/link";
import { signIn } from "@/lib/api/session";
import { safeNext } from "@/lib/session";

const FIELD = "mt-1 block min-h-11 w-full rounded border bg-[var(--background)] px-3";

export default function SignInPage() {
  const [state, setState] = useState({ busy: false, error: "" });
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setState({ busy: true, error: "" });
    try {
      await signIn(String(form.get("name")), String(form.get("password")));
      window.location.replace(safeNext(new URLSearchParams(window.location.search).get("next")));
    } catch (error) {
      setState({ busy: false, error: error instanceof Error ? error.message : "Sign-in failed" });
    }
  }
  return <main className="mx-auto w-full max-w-md space-y-5 p-6">
    <h1 className="text-3xl font-bold">Sign in</h1>
    <form onSubmit={submit} className="space-y-4">
      <label className="block">Email or user name<input className={FIELD} name="name" required maxLength={254} autoComplete="username" autoCapitalize="none" spellCheck={false} /></label>
      <label className="block">Password<input className={FIELD} name="password" type="password" required maxLength={200} autoComplete="current-password" /></label>
      <p role="alert" className="text-red-700 dark:text-red-400">{state.error}</p>
      <button className="min-h-11 rounded border px-5 font-semibold disabled:opacity-60" disabled={state.busy}>{state.busy ? "Signing in…" : "Sign in"}</button>
    </form>
    <p>No account? <Link className="text-blue-600 underline dark:text-blue-400" href="/sample">Open the public sample</Link>.</p>
  </main>;
}
