// Visibility-aware polling loop, free of React so it can be unit tested.
export type PollerEnv = {
  visible: () => boolean;
  onVisibilityChange: (listener: () => void) => () => void;
  setTimer: (callback: () => void, ms: number) => unknown;
  clearTimer: (timer: unknown) => void;
  now: () => number;
};

export function browserEnv(): PollerEnv {
  return {
    visible: () => document.visibilityState === "visible",
    onVisibilityChange: listener => {
      document.addEventListener("visibilitychange", listener);
      return () => document.removeEventListener("visibilitychange", listener);
    },
    setTimer: (callback, ms) => setTimeout(callback, ms),
    clearTimer: timer => clearTimeout(timer as ReturnType<typeof setTimeout>),
    now: () => Date.now(),
  };
}

// Loads now, then every intervalMs while the page is visible. Hidden
// (background) tabs make no requests. When a tab becomes visible again it
// refreshes at once only if the last load is at least one interval old, so
// quick tab switches do not trigger extra requests. At most one load runs at
// a time; ticks during a slow load are skipped. Returns a stop function.
export function startPolling(load: (signal: AbortSignal) => unknown, intervalMs: number, env: PollerEnv = browserEnv()): () => void {
  let timer: unknown = null;
  let stopped = false;
  let lastLoad = -Infinity;
  let inFlight = false;
  const controller = new AbortController();
  const clear = () => { if (timer !== null) env.clearTimer(timer); timer = null; };
  const schedule = (delay: number) => {
    clear();
    if (!stopped && env.visible()) timer = env.setTimer(tick, Math.max(0, delay));
  };
  function tick() {
    schedule(intervalMs);
    // A slow response must not stack a second request behind it.
    if (inFlight) return;
    inFlight = true;
    lastLoad = env.now();
    Promise.resolve(controller.signal).then(load).catch(() => undefined).finally(() => { inFlight = false; });
  }
  const unsubscribe = env.onVisibilityChange(() => {
    if (!env.visible()) return clear();
    schedule(lastLoad + intervalMs - env.now());
  });
  if (env.visible()) tick();
  // Stopping (page change, manual refresh, unmount) cancels the request in flight.
  return () => { stopped = true; clear(); unsubscribe(); controller.abort(); };
}
