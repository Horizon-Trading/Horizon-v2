"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { getFeedStatus } from "@/lib/api/health";
import { getSession, signOut } from "@/lib/api/session";
import type { Session } from "@/lib/session";
import { describeFeed, navigation } from "@/lib/shell";
import { usePolled } from "@/lib/usePolled";

function FeedHealth() {
  const { section } = usePolled(getFeedStatus);
  const { symbol, text } = describeFeed(section.value, section.error);
  return <span role="status"><span aria-hidden>{symbol} </span>{text}</span>;
}

function Account() {
  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    getSession(controller.signal).then(setSession).catch(() => undefined);
    // Back must not show a page kept from before signing out.
    const restored = (event: PageTransitionEvent) => { if (event.persisted) window.location.reload(); };
    window.addEventListener("pageshow", restored);
    return () => { controller.abort(); window.removeEventListener("pageshow", restored); };
  }, []);
  if (!session?.signed_in) return null;
  return <span className="ml-auto flex flex-wrap items-center gap-x-3 text-sm">
    {session.has_account ? <Link className="flex min-h-11 items-center underline [overflow-wrap:anywhere]" href="/account">{session.email}</Link> : <span>Shared login</span>}
    <button className="min-h-11 underline" onClick={() => signOut().catch(() => setError("Could not sign out. Try again."))}>Sign out</button>
    {error && <span role="alert" className="text-red-700 dark:text-red-400">{error}</span>}
  </span>;
}

export default function SiteHeader() {
  const { sample, signedOut, mode, links } = navigation(usePathname());
  return <header className="border-b border-gray-300 dark:border-gray-700">
    <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-10 focus:bg-[var(--background)] focus:p-3">Skip to content</a>
    <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-x-6 px-6 pt-2">
      <Link href="/" prefetch={false} className="flex min-h-11 items-center text-lg font-bold">Horizon</Link>
      <nav aria-label="Main" className="flex flex-wrap gap-x-5">
        {links.map(link => <Link key={link.href} href={link.href} aria-current={link.current ? "page" : undefined}
          className={"flex min-h-11 items-center underline-offset-4 " + (link.current ? "font-semibold underline" : "hover:underline")}>{link.name}</Link>)}
      </nav>
      {!signedOut && !sample && <Account />}
    </div>
    {!signedOut && <p className="mx-auto flex w-full max-w-6xl flex-wrap gap-x-5 gap-y-1 px-6 pb-3 text-sm">
      <span>Data: {mode}</span>{!sample && <FeedHealth />}
      <Link className="text-blue-600 underline dark:text-blue-400" prefetch={false} href={sample ? "/signals" : "/sample"}>{sample ? "Private dashboard (sign-in required)" : "Public sample"}</Link>
    </p>}
  </header>;
}
