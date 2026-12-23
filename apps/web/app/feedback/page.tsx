"use client";
import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { isAbort } from "@/lib/api/client";
import { deleteFeedback, getFeedback, sendFeedback, type Feedback } from "@/lib/api/feedback";
import { getSession } from "@/lib/api/session";

const FIELD = "mt-1 block w-full rounded border bg-[var(--background)] px-3 py-2";

export default function FeedbackPage() {
  const [sent, setSent] = useState<Feedback[] | "no account" | null>(null);
  const [message, setMessage] = useState({ text: "", error: false });
  useEffect(() => {
    const controller = new AbortController();
    getSession(controller.signal).then(async session => setSent(session.has_account ? await getFeedback(controller.signal) : "no account"))
      .catch(problem => { if (!isAbort(problem)) setMessage({ text: "Your feedback could not be loaded. Reload the page to try again.", error: true }); });
    return () => controller.abort();
  }, []);

  const fail = (problem: unknown) => setMessage({ text: problem instanceof Error ? problem.message : "That did not work", error: true });
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget, values = new FormData(form);
    const did_next = String(values.get("did_next")).trim();
    if (!did_next) return setMessage({ text: "Tell us what you did next.", error: true });
    try {
      const added = await sendFeedback({ did_next, would_miss: String(values.get("would_miss")).trim(), may_contact: values.has("may_contact") });
      setSent(shown => Array.isArray(shown) ? [added, ...shown] : shown);
      setMessage({ text: "Thank you. Your feedback was sent.", error: false });
      form.reset();
    } catch (problem) { fail(problem); }
  }
  async function remove(id: string) {
    try {
      await deleteFeedback(id);
      setSent(shown => Array.isArray(shown) ? shown.filter(item => item.id !== id) : shown);
      setMessage({ text: "Deleted.", error: false });
    } catch (problem) { fail(problem); }
  }

  return <main className="mx-auto w-full max-w-2xl space-y-6 p-6">
    <h1 className="text-3xl font-bold">Feedback</h1>
    <p role="alert" className="text-red-700 dark:text-red-400">{message.error ? message.text : ""}</p>
    {sent === "no account" ? <p>Feedback needs your own account. <Link className="underline" href="/sign-in">Sign in with an account</Link>.</p>
      : !sent ? !message.error && <p role="status">Loading…</p> : <>
        <form onSubmit={submit} className="space-y-4">
          <label className="block">Think of the last signal you opened. What did you do next?<textarea className={FIELD} name="did_next" rows={4} required maxLength={2000} /></label>
          <label className="block">What would you miss if Horizon were gone tomorrow? (optional)<textarea className={FIELD} name="would_miss" rows={4} maxLength={2000} /></label>
          <label className="flex min-h-11 items-center gap-3"><input type="checkbox" name="may_contact" />You may email me about this answer</label>
          <p className="text-sm">Only the people who run Horizon can read this. Please leave out account numbers and other private details.</p>
          <button className="min-h-11 rounded border px-5 font-semibold">Send feedback</button>
          <p role="status">{message.error ? "" : message.text}</p>
        </form>
        {sent.length > 0 && <section className="space-y-3"><h2 className="text-xl font-semibold">What you sent</h2>
          <ul className="space-y-3">{sent.map(item => <li key={item.id} className="space-y-2 rounded border border-gray-300 p-4 [overflow-wrap:anywhere] dark:border-gray-700">
            <p className="whitespace-pre-wrap">{item.did_next}</p>
            {item.would_miss && <p className="whitespace-pre-wrap">Would miss: {item.would_miss}</p>}
            <p className="flex flex-wrap items-center gap-4 text-sm"><span>{new Date(item.created_at).toLocaleDateString()} · {item.may_contact ? "You may be emailed about it" : "No email"}</span>
              <button className="min-h-11 underline" onClick={() => remove(item.id)}>Delete</button></p>
          </li>)}</ul></section>}
      </>}
  </main>;
}
