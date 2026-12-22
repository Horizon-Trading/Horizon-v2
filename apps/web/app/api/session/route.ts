import type { NextRequest } from "next/server";
import { callApi, readBody } from "../../../lib/server-api.ts";
import { cookie, sameOrigin, SESSION_COOKIE } from "../../../lib/session.ts";

const noStore = { "Cache-Control": "no-store" };
const answer = (detail: string, status: number) => Response.json({ detail }, { status, headers: noStore });

// Who is signed in.
export async function GET(request: NextRequest) {
  try {
    const response = await callApi(["session"], "", request.cookies.get(SESSION_COOKIE)?.value);
    return new Response(await response.text(), { status: response.status, headers: { ...noStore, "Content-Type": "application/json" } });
  } catch {
    return answer("API unavailable", 503);
  }
}

// Sign in. The token stays in a cookie that page scripts cannot read.
export async function POST(request: NextRequest) {
  if (!sameOrigin(request.headers)) return answer("Not allowed", 403);
  try {
    const body = await readBody(request);
    if (body === null) return answer("Too large", 413);
    const response = await callApi(["session"], "", undefined, { method: "POST", body });
    // Validation errors repeat the input, so they are not passed on.
    if (response.status === 401 || response.status === 422) return answer("The name or password is wrong", 401);
    if (!response.ok) return answer(response.status === 429 ? "Too many attempts. Wait a few minutes." : "Sign-in is not available right now", response.status);
    const { token, expires_at, session } = await response.json();
    return Response.json(session, { headers: { ...noStore, "Set-Cookie": cookie(token, expires_at) } });
  } catch {
    return answer("API unavailable", 503);
  }
}

// Sign out. The browser forgets the session even if the API cannot be reached.
export async function DELETE(request: NextRequest) {
  if (!sameOrigin(request.headers)) return answer("Not allowed", 403);
  let ended = true;
  try {
    ended = (await callApi(["session"], "", request.cookies.get(SESSION_COOKIE)?.value, { method: "DELETE" })).ok;
  } catch {
    ended = false;
  }
  return Response.json({ ended }, { headers: { ...noStore, "Set-Cookie": cookie("", null), "Clear-Site-Data": '"cache", "storage"' } });
}
