import { addTicker, createWatchlist, removeTicker } from "@/lib/api/watchlists";
import type { Watchlists } from "@/lib/useWatchlists";

// Adds a symbol to a watchlist, or takes it out, without leaving the signal list.
export default function WatchMenu({ ticker, watchlists }: { ticker: string; watchlists: Watchlists }) {
  const { lists, change } = watchlists;
  if (!lists) return null;
  const watched = lists.filter(list => list.tickers.includes(ticker)).map(list => list.name);
  return <details className="mt-1">
    <summary className="flex min-h-11 cursor-pointer items-center underline sm:min-h-8" aria-label={"Watchlists for " + ticker}>{watched.length ? "✓ Watching" : "+ Watch"}</summary>
    <div className="space-y-1 rounded border p-2">
      {lists.map(list => <label key={list.id} className="flex min-h-11 items-center gap-2 [overflow-wrap:anywhere] sm:min-h-8">
        <input type="checkbox" checked={list.tickers.includes(ticker)} onChange={event => {
          const add = event.target.checked;
          void change(() => (add ? addTicker : removeTicker)(list.id, ticker));
        }} />{list.name}</label>)}
      {lists.length === 0 && <button className="min-h-11 text-left underline" onClick={() => change(async () => addTicker((await createWatchlist("My watchlist")).id, ticker))}>Start a watchlist with {ticker}</button>}
    </div>
  </details>;
}
