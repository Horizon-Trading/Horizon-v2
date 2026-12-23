export const SESSION_COOKIE = "horizon_session";
export type Session = { signed_in: boolean; email: string | null; has_account: boolean };

// Where to go after signing in: only a page of this site.
export function safeNext(next: string | null): string {
  return next && /^\/(?![/\\])[^\\\s]*$/.test(next) && !/^\/(api|sign-in)([/?]|$)/.test(next) ? next : "/signals";
}

// Browsers always send Origin with a request that changes something. Another
// site's page must not be able to use the visitor's session.
export function sameOrigin(headers: { get: (name: string) => string | null }): boolean {
  const origin = headers.get("origin");
  if (!origin || !URL.canParse(origin)) return false;
  const host = new URL(origin).host;
  return host === headers.get("host") || host === headers.get("x-forwarded-host");
}

export function cookie(token: string, expiresAt: string | null): string {
  const life = expiresAt ? "Expires=" + new Date(expiresAt).toUTCString() : "Max-Age=0";
  return SESSION_COOKIE + "=" + token + "; Path=/; HttpOnly; SameSite=Lax; " + life + (process.env.APP_ENV === "production" ? "; Secure" : "");
}
