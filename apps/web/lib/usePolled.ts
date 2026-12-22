import { useEffect, useState } from "react";
import type { Reply } from "./api/client";
import { startPolling } from "./poller";
import { POLL_INTERVAL_MS } from "./polling";
import { applyReply, emptySection, type Section } from "./sections";

// Loads now and on every poll. Pass a stable `load` (module function or
// useCallback): a new one starts again with an empty section.
export function usePolled<T>(load: (signal: AbortSignal) => Promise<Reply<T>>) {
  const [state, setState] = useState<{ load: unknown; revision: number; section: Section<T>; checkedAt: number }>(
    { load, revision: -1, section: emptySection(), checkedAt: 0 });
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let active = true;
    const stop = startPolling(async signal => {
      const [result] = await Promise.allSettled([load(signal)]);
      if (!active) return;
      const now = Date.now();
      setState(previous => ({ load, revision, checkedAt: now,
        section: applyReply(previous.load === load ? previous.section : emptySection<T>(), result, now) }));
    }, POLL_INTERVAL_MS);
    return () => { active = false; stop(); };
  }, [load, revision]);
  const current = state.load === load;
  return { section: current ? state.section : emptySection<T>(), checkedAt: current ? state.checkedAt : 0,
    busy: !current || state.revision !== revision, refresh: () => setRevision(revision + 1) };
}
