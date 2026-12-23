"use client";
import { useEffect, useState, type FormEvent } from "react";
import { getBeta, requestBeta } from "@/lib/api/beta";

const FIELD = "mt-1 block w-full rounded border bg-[var(--background)] px-3";

// Shown only while the beta takes requests.
export default function BetaForm() {
  const [contact, setContact] = useState<string | null>(null);
  const [state, setState] = useState({ step: "ready", error: "" });
  useEffect(() => {
    const controller = new AbortController();
    getBeta(controller.signal).then(beta => setContact(beta.open ? beta.contact : null)).catch(() => undefined);
    return () => controller.abort();
  }, []);
  if (!contact) return null;
  if (state.step === "done") return <p role="status" className="font-semibold">Thank you. Your request is in. We will write to you if a place opens.</p>;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget), text = (name: string) => String(form.get(name) ?? "");
    setState({ step: "busy", error: "" });
    try {
      await requestBeta({ email: text("email"), contact_preference: text("contact_preference"), workflow: text("workflow"), website: text("website") });
      setState({ step: "done", error: "" });
    } catch (error) {
      setState({ step: "ready", error: error instanceof Error ? error.message : "Your request was not sent" });
    }
  }

  return <form onSubmit={submit} className="max-w-xl space-y-4">
    <label className="block">Email<input className={FIELD + " min-h-11"} name="email" type="email" required maxLength={254} autoComplete="email" /></label>
    <label className="block">How do you trade around news? (optional)<textarea className={FIELD + " py-2"} name="workflow" rows={3} maxLength={500} /></label>
    <fieldset><legend>What may we email you about?</legend>
      <label className="flex min-h-11 items-center gap-3"><input type="radio" name="contact_preference" value="invite_only" required />Only my beta invitation</label>
      <label className="flex min-h-11 items-center gap-3"><input type="radio" name="contact_preference" value="updates" />My invitation and news about Horizon</label>
    </fieldset>
    {/* People do not see this field; programs that fill in every field do. */}
    <div aria-hidden className="absolute -left-[9999px]"><label>Website<input name="website" tabIndex={-1} autoComplete="off" /></label></div>
    <p className="text-sm">We keep your answers private and use them only for this beta. To have them deleted, write to <a className="underline" href={"mailto:" + contact}>{contact}</a>.</p>
    <p role="alert" className="text-red-700 dark:text-red-400">{state.error}</p>
    <button className="min-h-11 rounded border px-5 font-semibold disabled:opacity-60" disabled={state.step === "busy"}>{state.step === "busy" ? "Sending…" : "Ask for an invitation"}</button>
  </form>;
}
