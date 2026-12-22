"use client";
import Link from "next/link";
import { useCallback, useState, type ReactNode } from "react";
import type { Reply } from "@/lib/api/client";
import type { FeedPage } from "@/lib/feed";
import { listQuery } from "@/lib/signalList";
import { usePolled } from "@/lib/usePolled";
import { useRememberList } from "./BackLink";
import ListState from "./ListState";

// A paged list whose address holds its filters and page. `fetchPage` and `merge`
// must be stable.
export default function Feed<T>({ path, params, fetchPage, merge, empty, children }: { path: string; params: { get: (name: string) => string | null };
  fetchPage: (query: string, signal: AbortSignal) => Promise<Reply<FeedPage<T>>>; merge: (shown: FeedPage<T>, fresh: FeedPage<T>) => FeedPage<T>;
  empty: string; children: (rows: T[], now: number) => ReactNode }) {
  const query = listQuery(params), cursor = params.get("cursor");
  const [opened, setOpened] = useState(0);  // changes when the reader asks for the new rows
  // eslint-disable-next-line react-hooks/exhaustive-deps -- `opened` starts the list again
  const load = useCallback((signal: AbortSignal) => fetchPage(query, signal), [fetchPage, query, opened]);
  const { section, checkedAt, busy, refresh } = usePolled(load, merge);
  useRememberList(path + query);
  const page = section.value;
  return <>
    <ListState section={section} isEmpty={page?.rows.length === 0} now={checkedAt} busy={busy} refresh={refresh} empty={cursor ? "Nothing older." : empty}>
      {/* Fixed height, so that this message never moves the list. */}
      <div className="h-11" role="status">{!!page?.newCount && !cursor && <button className="min-h-11 rounded border border-blue-600 px-4"
        onClick={() => { setOpened(opened + 1); window.scrollTo({ top: 0 }); }}>Show {page.newCount} new</button>}</div>
      {page && children(page.rows, checkedAt)}
    </ListState>
    <nav className="flex gap-5" aria-label="Pages">
      {cursor && <Link className="flex min-h-11 items-center underline" href={path + listQuery(params, { cursor: "" })}>Newest</Link>}
      {page?.nextCursor && <Link className="flex min-h-11 items-center underline" href={path + listQuery(params, { cursor: page.nextCursor })}>Older</Link>}
    </nav>
  </>;
}
