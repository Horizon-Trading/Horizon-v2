import type { Session } from "../session";
import { getJson, sendJson } from "./client";

export const getSession = (signal?: AbortSignal) => getJson<Session>("/session", signal);
export const signIn = (name: string, password: string) => sendJson<Session>("POST", "/session", { name, password });

// Leaves by loading a new page, so nothing private stays in memory.
export async function signOut() {
  await sendJson("DELETE", "/session");
  sessionStorage.clear();
  window.location.replace("/sign-in");
}
