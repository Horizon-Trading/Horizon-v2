import { useCallback, useEffect, useState } from "react";
import { isAbort } from "./api/client";
import { getSession } from "./api/session";
import { getWatchlists, type Watchlist } from "./api/watchlists";

export type Watchlists = { lists: Watchlist[] | null; hasAccount: boolean | null; error: string; change: (action: () => Promise<unknown>) => Promise<boolean> };

// The signed-in person's watchlists. `change` runs an action, then reads the lists
// again, so the page always shows what was saved. It returns whether it worked.
export function useWatchlists(): Watchlists {
  const [lists, setLists] = useState<Watchlist[] | null>(null);
  const [hasAccount, setHasAccount] = useState<boolean | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    (async () => {
      const { has_account } = await getSession(controller.signal);
      setHasAccount(has_account);
      if (has_account) setLists(await getWatchlists(controller.signal));
    })().catch(problem => { if (!isAbort(problem)) setError("Your watchlists could not be loaded. Reload the page to try again."); });
    return () => controller.abort();
  }, []);
  const change = useCallback(async (action: () => Promise<unknown>) => {
    setError("");
    let worked = true;
    try { await action(); } catch (problem) { worked = false; setError(problem instanceof Error ? problem.message : "The change was not saved"); }
    try { setLists(await getWatchlists()); } catch { setError("The watchlists could not be read again. Reload the page."); }
    return worked;
  }, []);
  return { lists, hasAccount, error, change };
}
