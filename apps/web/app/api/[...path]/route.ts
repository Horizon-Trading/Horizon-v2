import type { NextRequest } from "next/server";
import { callApi, clientAddress, readBody } from "../../../lib/server-api.ts";
import { SESSION_COOKIE, sameOrigin } from "../../../lib/session.ts";

const READABLE = ["health", "ready", "status", "feed-status", "news", "signals", "portfolio", "performance", "sample"];
// May change things: personal data, where FastAPI decides whose, and forms that need no account.
const CHANGEABLE = ["account", "unsubscribe", "beta", "usage"];
type Context = { params: Promise<{ path: string[] }> };

async function forward(request: NextRequest, { params }: Context) {
  const { path } = await params, reading = request.method === "GET";
  if (!path.length || !(CHANGEABLE.includes(path[0]) || (reading && READABLE.includes(path[0])))) return Response.json({ detail: "Not found" }, { status: 404 });
  if (!reading && !sameOrigin(request.headers)) return Response.json({ detail: "Not allowed" }, { status: 403 });
  try {
    const body = reading ? "" : await readBody(request);
    if (body === null) return Response.json({ detail: "Too large" }, { status: 413 });
    const response = await callApi(path, request.nextUrl.search, request.cookies.get(SESSION_COOKIE)?.value, { method: request.method, client: reading ? undefined : clientAddress(request.headers), ...(body && { body }) });
    const headers = new Headers({ "Content-Type": "application/json", "Cache-Control": "no-store" });
    // Paging, and whether the API had to serve a saved copy.
    for (const name of ["X-Next-Cursor", "X-Data-Stale", "X-Data-Age-Seconds"]) {
      const value = response.headers.get(name);
      if (value) headers.set(name, value);
    }
    return new Response(response.status === 204 ? null : await response.text(), { status: response.status, headers });
  } catch {
    return Response.json({ detail: "API unavailable" }, { status: 503 });
  }
}

export { forward as GET, forward as POST, forward as PUT, forward as DELETE };
