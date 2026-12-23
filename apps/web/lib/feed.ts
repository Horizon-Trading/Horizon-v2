// A page of a list that refreshes without moving under the reader.
export type FeedPage<T> = { rows: T[]; nextCursor: string | null; newCount: number };

// Refreshing updates the rows on screen but never moves them: newer rows are
// only counted, and shown when the reader asks.
export const mergeBy = <T extends { id: string }>(time: (row: T) => string) => (shown: FeedPage<T>, fresh: FeedPage<T>): FeedPage<T> => {
  if (!shown.rows.length) return fresh;
  const newest = Date.parse(time(shown.rows[0]));
  const latest = new Map(fresh.rows.map(row => [row.id, row]));
  const known = new Set(shown.rows.map(row => row.id));
  const newer = fresh.rows.filter(row => !known.has(row.id) && Date.parse(time(row)) >= newest);
  return { ...shown, rows: shown.rows.map(row => latest.get(row.id) ?? row), newCount: newer.length };
};

// Where "back" leads: the list address the reader last had open in this tab.
// Anything but one of our list addresses is ignored.
export const listKey = (sample: boolean) => sample ? "horizon:sample-list" : "horizon:list";
export function backTarget(stored: string | null, sample: boolean): { href: string; name: string } {
  const allowed = sample ? /^\/sample(\?[^#]*)?$/ : /^\/(news|signals)(\?[^#]*)?$/;
  const href = stored && allowed.test(stored) ? stored : sample ? "/sample" : "/signals";
  return { href, name: sample ? "Back to the sample" : href.startsWith("/news") ? "Back to news" : "Back to signals" };
}
