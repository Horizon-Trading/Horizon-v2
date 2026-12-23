// Server only: calls FastAPI with the API token and the visitor's session.
export function callApi(path: string[], search: string, session: string | undefined, { client, ...init }: { method?: string; body?: string; client?: string } = {}): Promise<Response> {
  // Vercel injects this binding at function runtime, not during build/middleware.
  const base = process.env.HORIZON_API_URL || process.env.API_INTERNAL_URL
    || (process.env.APP_ENV !== "production" ? "http://127.0.0.1:8000" : undefined);
  if (!base) return Promise.resolve(Response.json({ detail: "API is not configured" }, { status: 503 }));
  const target = new URL(path.map(encodeURIComponent).join("/"), base.replace(/\/$/, "") + "/");
  target.search = search;
  return fetch(target, { ...init, cache: "no-store", signal: AbortSignal.timeout(15000), redirect: "error",
    headers: { "x-horizon-token": process.env.HORIZON_API_TOKEN || "", ...(session && { "x-horizon-session": session }),
      ...(client && { "x-horizon-client": client }),
      ...(init.body !== undefined && { "Content-Type": "application/json" }) } });
}

// The visitor's address as seen by the proxy in front of this server, which appends it
// last. FastAPI uses it to limit repeated requests and does not store it.
export const clientAddress = (headers: Headers) => headers.get("x-forwarded-for")?.split(",").pop()?.trim() || undefined;

const MAX_BODY = 10_000;
// The request's JSON text, or null when it is too large.
export async function readBody(request: Request): Promise<string | null> {
  if (Number(request.headers.get("content-length")) > MAX_BODY) return null;
  const body = await request.text();
  return body.length > MAX_BODY ? null : body;
}
