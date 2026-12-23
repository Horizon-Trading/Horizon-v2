import { getJson, sendJson } from "./client";

export const getBeta = (signal?: AbortSignal) => getJson<{ open: boolean; contact: string | null }>("/beta", signal);
export const requestBeta = (values: { email: string; contact_preference: string; workflow: string; website: string }) => sendJson<unknown>("POST", "/beta", values);
