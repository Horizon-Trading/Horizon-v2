import { getJson, sendJson } from "./api/client.ts";

// Whether usage may be recorded: null means not asked yet, undefined not known yet.
export type Choice = boolean | null | undefined;
const SAMPLE_KEY = "horizon:sample-usage";
const listeners = new Set<() => void>();
let account: Choice;
const changed = () => listeners.forEach(listener => listener());

export const subscribe = (listener: () => void) => { listeners.add(listener); return () => { listeners.delete(listener); }; };
export const accountChoice = (): Choice => account;
// Visitors without an account keep their choice in this browser.
export const sampleChoice = (): Choice => ({ yes: true, no: false })[localStorage.getItem(SAMPLE_KEY) ?? ""] ?? null;

export async function loadAccountChoice(signal?: AbortSignal) {
  account = (await getJson<{ allowed: boolean | null }>("/account/usage", signal)).allowed;
  changed();
}
export async function chooseForAccount(allowed: boolean) {
  await sendJson("PUT", "/account/usage", { allowed });
  account = allowed;
  changed();
}
export function chooseForSample(allowed: boolean) {
  localStorage.setItem(SAMPLE_KEY, allowed ? "yes" : "no");
  changed();
}

// Counts once per tab and subject. The subject stays in this browser; only the kind
// and a random number are sent, and the server ignores a number it has seen.
export async function count(kind: "sample_opened" | "signal_inspected" | "visit", subject = "") {
  const key = "horizon:event:" + kind + ":" + subject, known = sessionStorage.getItem(key);
  if (known === "sent") return;
  const event_id = known ?? crypto.randomUUID();
  sessionStorage.setItem(key, event_id);
  try {
    await (kind === "sample_opened" ? sendJson("POST", "/usage/sample", { event_id }) : sendJson("POST", "/account/usage/events", { event_id, kind }));
    sessionStorage.setItem(key, "sent");
  } catch { /* Tried again on the next page. */ }
}
