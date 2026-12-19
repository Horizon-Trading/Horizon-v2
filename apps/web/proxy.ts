import { NextResponse, type NextRequest } from "next/server";
import { timingSafeEqual } from "node:crypto";
import { isPublicPath } from "./lib/public-paths";

// Shown when a visitor cancels the sign-in prompt.
const SIGN_IN_PAGE='<!doctype html><html lang="en"><title>Horizon</title><h1>Sign-in required</h1><p>You can <a href="/sample">view a public sample</a> without signing in.</p></html>';

export function proxy(request: NextRequest) {
  if(isPublicPath(request.nextUrl.pathname)) return NextResponse.next();
  const password=process.env.DASHBOARD_PASSWORD;
  if(process.env.APP_ENV==="production" && (!password || password.length<16 || !process.env.HORIZON_API_TOKEN)) {
    return new NextResponse("Dashboard access is not configured",{status:503});
  }
  if(!password) return NextResponse.next();
  const expected=Buffer.from("Basic "+Buffer.from((process.env.DASHBOARD_USER || "horizon")+":"+password).toString("base64"));
  const received=Buffer.from(request.headers.get("authorization") || "");
  if(received.length===expected.length && timingSafeEqual(received,expected)) return NextResponse.next();
  return new NextResponse(SIGN_IN_PAGE,{status:401,headers:{"Content-Type":"text/html; charset=utf-8","WWW-Authenticate":"Basic realm=\"Horizon\", charset=\"UTF-8\""}});
}
export const config={matcher:["/((?!_next/static|_next/image|favicon.ico).*)"]};
