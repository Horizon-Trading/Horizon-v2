// Longer than the proxy (15 s), which is longer than the API database timeout
// (10 s), so the innermost layer fails first with a clear error.
export const REQUEST_TIMEOUT_MS = 20000;

// `signal` cancels a request the page no longer needs (page change, refresh,
// unmount); the timeout bounds every request either way.
async function request(path: string, signal?: AbortSignal, init: RequestInit = {}): Promise<Response> {
  const base = "/api";
  const timeout = AbortSignal.timeout(REQUEST_TIMEOUT_MS);
  let response: Response;
  try {
    response = await fetch(base.replace(/\/$/, "") + path, {
      ...init, cache: "no-store", signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "TimeoutError") throw new Error("Request timed out");
    if (error instanceof TypeError) throw new Error("API unreachable");
    throw error; // cancellations propagate unchanged
  }
  if (response.status === 401 && path !== "/session" && typeof window !== "undefined") leave();
  if (!response.ok) {
    const detail = init.method ? (await response.json().catch(() => null))?.detail : null;
    throw new Error(typeof detail === "string" ? detail : describeStatus(response.status));
  }
  return response;
}

// The session ended, perhaps in another tab. Loading a new page drops everything
// private that is still on screen or in memory.
function leave() {
  sessionStorage.clear();
  window.location.replace("/sign-in?next=" + encodeURIComponent(window.location.pathname + window.location.search));
}

// Changes something. Errors carry the server's own explanation.
export async function sendJson<T>(method: "POST" | "PUT" | "PATCH" | "DELETE", path: string, body?: unknown): Promise<T> {
  const response = await request(path, undefined, { method, ...(body !== undefined && { body: JSON.stringify(body), headers: { "Content-Type": "application/json" } }) });
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  return (await request(path, signal)).json() as Promise<T>;
}

// `savedSeconds` is the age of a saved copy, served because the database did not
// answer; null means the data is live. `nextCursor` is null on the last page.
export type Reply<T> = { value: T; nextCursor: string | null; savedSeconds: number | null };

export async function getReply<T>(path: string, signal?: AbortSignal): Promise<Reply<T>> {
  const response = await request(path, signal);
  return { value: await response.json() as T, nextCursor: response.headers.get("X-Next-Cursor"),
    savedSeconds: response.headers.get("X-Data-Stale") === "true" ? Number(response.headers.get("X-Data-Age-Seconds")) || 0 : null };
}

export function describeStatus(status: number): string {
  if (status === 401) return "Sign in to continue";
  if (status === 404) return "Not found";
  if (status === 422) return "A filter is not valid (422)";
  if (status === 503) return "Data service unavailable (503)";
  if (status === 502 || status === 504) return "API unreachable (" + status + ")";
  return "API request failed (" + status + ")";
}

export const isAbort = (error: unknown) => error instanceof DOMException && error.name === "AbortError";
