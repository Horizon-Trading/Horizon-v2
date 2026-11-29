// Longer than the proxy (15 s), which is longer than the API database timeout
// (10 s), so the innermost layer fails first with a clear error.
export const REQUEST_TIMEOUT_MS = 20000;

// `signal` cancels a request the page no longer needs (page change, refresh,
// unmount); the timeout bounds every request either way.
export async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const base = "/api";
  const timeout = AbortSignal.timeout(REQUEST_TIMEOUT_MS);
  const response = await fetch(base.replace(/\/$/, "") + path, {
    cache: "no-store", signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
  });
  if (!response.ok) throw new Error(response.status === 404 ? "Not found" : "API request failed (" + response.status + ")");
  return response.json() as Promise<T>;
}

export const isAbort = (error: unknown) => error instanceof DOMException && error.name === "AbortError";
