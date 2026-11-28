// Visibility-aware polling loop, free of React so it can be unit tested.
export type PollerEnv = {
  visible: () => boolean;
  onVisibilityChange: (listener: () => void) => () => void;
  setTimer: (callback: () => void, ms: number) => unknown;
  clearTimer: (timer: unknown) => void;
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
  };
}

// Loads now, then every intervalMs while the page is visible. Hidden
// (background) tabs make no requests. Returns a function that stops polling.
export function startPolling(load: () => unknown, intervalMs: number, env: PollerEnv = browserEnv()): () => void {
  let timer: unknown = null;
  let stopped = false;
  const clear = () => { if (timer !== null) env.clearTimer(timer); timer = null; };
  const schedule = () => {
    clear();
    if (!stopped && env.visible()) timer = env.setTimer(tick, intervalMs);
  };
  function tick() { void load(); schedule(); }
  const unsubscribe = env.onVisibilityChange(() => (env.visible() ? schedule() : clear()));
  void load();
  schedule();
  return () => { stopped = true; clear(); unsubscribe(); };
}
