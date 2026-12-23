import { NextResponse, type NextRequest } from "next/server";
import { isPublicPath } from "./lib/public-paths";
import { SESSION_COOKIE } from "./lib/session";

// Sends visitors without a session to the sign-in page. Pages hold no data of
// their own; the API checks the session itself on every request.
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  // Signed-in people go straight to their dashboard, also from older links such as /?ticker=.
  if (pathname === "/" && request.cookies.has(SESSION_COOKIE)) return NextResponse.redirect(new URL("/signals" + search, request.url));
  if (isPublicPath(pathname)) return NextResponse.next();
  const production = process.env.APP_ENV === "production";
  if (production && !process.env.HORIZON_API_TOKEN) return new NextResponse("Dashboard access is not configured", { status: 503 });
  if (!production && !process.env.DASHBOARD_PASSWORD) return NextResponse.next();
  if (request.cookies.has(SESSION_COOKIE)) return NextResponse.next();
  if (pathname.startsWith("/api/")) return NextResponse.json({ detail: "Sign in to continue" }, { status: 401 });
  const target = new URL("/sign-in", request.url);
  target.searchParams.set("next", pathname + search);
  return NextResponse.redirect(target);
}
export const config = { matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"] };
