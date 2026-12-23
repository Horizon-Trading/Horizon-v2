import Link from "next/link";
import { age } from "@/lib/sections";
import { categoryName, describeDirection, describeStatus } from "@/lib/signalList";
import type { SignalSummary } from "@/lib/types/Signal";
import type { Watchlists } from "@/lib/useWatchlists";
import WatchMenu from "./WatchMenu";

const COLUMNS = "sm:grid sm:grid-cols-[6.5rem_minmax(0,1fr)_4.5rem_9.5rem] sm:gap-4";

export default function SignalList({ signals, now, basePath = "/signals/", watchlists }: { watchlists?: Watchlists; signals: SignalSummary[]; now: number; basePath?: string }) {
  return <div className="text-sm">
    <div aria-hidden className={"hidden border-b pb-2 font-semibold " + COLUMNS}><span>Symbol</span><span>News</span><span>Score</span><span>Direction</span></div>
    <ul>{signals.map(signal => {
      const direction = describeDirection(signal.direction), published = signal.news_event?.published_at ?? signal.created_at;
      return <li key={signal.id} className={"space-y-1 border-b border-gray-300 py-3 sm:space-y-0 dark:border-gray-700 " + COLUMNS}>
        <div><Link className="text-base font-semibold underline" prefetch={false} title={"All signals for " + signal.ticker} href={(basePath.startsWith("/sample") ? "/sample" : "/signals") + "?ticker=" + encodeURIComponent(signal.ticker)}>{signal.ticker}</Link>{watchlists && <WatchMenu ticker={signal.ticker} watchlists={watchlists} />}</div>
        <div className="min-w-0 space-y-1">
          <Link className="block text-base font-medium text-blue-600 underline [overflow-wrap:anywhere] dark:text-blue-400" prefetch={false} href={basePath + signal.id}>{signal.news_event?.title ?? "News text unavailable"}</Link>
          <p>{categoryName(signal.news_event?.event_type)} · <time dateTime={published} title={new Date(published).toLocaleString()}>{age(now - Date.parse(published))}</time></p>
          <p>{describeStatus(signal)}</p>
        </div>
        <p className="tabular-nums"><span className="sm:sr-only">Score </span>{signal.score === null ? "None" : <><strong className="text-base">{Math.round(signal.score)}</strong> / 100</>}</p>
        <p><span aria-hidden>{direction.symbol} </span>{direction.text}</p>
      </li>;
    })}</ul>
  </div>;
}
