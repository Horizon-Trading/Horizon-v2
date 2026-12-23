import { getJson, sendJson } from "./client";

export type Feedback = { id: string; did_next: string; would_miss: string | null; may_contact: boolean; created_at: string };
export const getFeedback = (signal?: AbortSignal) => getJson<Feedback[]>("/account/feedback", signal);
export const sendFeedback = (values: Pick<Feedback, "did_next" | "may_contact"> & { would_miss: string }) => sendJson<Feedback>("POST", "/account/feedback", values);
export const deleteFeedback = (id: string) => sendJson<void>("DELETE", "/account/feedback/" + encodeURIComponent(id));
