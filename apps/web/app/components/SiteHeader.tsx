"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { getFeedStatus } from "@/lib/api/health";
import { describeFeed, navigation } from "@/lib/shell";
import { usePolled } from "@/lib/usePolled";

function FeedHealth() {
  const { section } = usePolled(getFeedStatus);
  const { symbol, text } = describeFeed(section.value, section.error);
  return <span role="status"><span aria-hidden>{symbol} </span>{text}</span>;
}

export default function SiteHeader() {
  const { sample, mode, links } = navigation(usePathname());
  return <header className="border-b border-gray-300 dark:border-gray-700">
    <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-10 focus:bg-[var(--background)] focus:p-3">Skip to content</a>
    <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-x-6 px-6 pt-2">
      <strong className="py-2 text-lg">Horizon</strong>
      <nav aria-label="Main" className="flex flex-wrap gap-x-5">
        {links.map(link => <Link key={link.href} href={link.href} aria-current={link.current ? "page" : undefined}
          className={"flex min-h-11 items-center underline-offset-4 " + (link.current ? "font-semibold underline" : "hover:underline")}>{link.name}</Link>)}
      </nav>
    </div>
    <p className="mx-auto flex w-full max-w-6xl flex-wrap gap-x-5 gap-y-1 px-6 pb-3 text-sm">
      <span>Data: {mode}</span>{!sample && <FeedHealth />}
      <Link className="text-blue-600 underline dark:text-blue-400" prefetch={false} href={sample ? "/" : "/sample"}>{sample ? "Private dashboard (sign-in required)" : "Public sample"}</Link>
    </p>
  </header>;
}
