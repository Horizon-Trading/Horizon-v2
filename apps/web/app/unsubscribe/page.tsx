"use client";
import { useState } from "react";
import { unsubscribe } from "@/lib/api/alerts";

// Opened from a message. Nothing changes until the button is pressed, because mail
// scanners open links too.
export default function UnsubscribePage() {
  const [state, setState] = useState<"ready" | "busy" | "done" | "failed">("ready");
  async function stop() {
    setState("busy");
    try { await unsubscribe(window.location.hash.slice(1)); setState("done"); } catch { setState("failed"); }
  }
  return <main className="mx-auto w-full max-w-md space-y-5 p-6">
    <h1 className="text-3xl font-bold">Stop alerts</h1>
    {state === "done" ? <p role="status">Alerts are off. Messages that were waiting are cancelled. You can turn alerts on again after signing in.</p> : <>
      <p>Horizon will stop sending you alert messages.</p>
      <button className="min-h-11 rounded border px-5 font-semibold disabled:opacity-60" disabled={state === "busy"} onClick={stop}>Stop alerts</button>
      <p role="alert" className="text-red-700 dark:text-red-400">{state === "failed" ? "That did not work. Check that you opened the whole link from the message, or try again." : ""}</p></>}
  </main>;
}
