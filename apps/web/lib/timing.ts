import type { TimingStage } from "./types/Signal";

const names = { published: "News published", received: "News received", snapshot_available: "Price snapshot ready", signal_created: "Signal created" };

export function formatSeconds(seconds: number): string {
  const size = Math.abs(seconds), sign = seconds < 0 ? "-" : "";
  if (size < 120) return sign + size.toFixed(1) + " s";
  return sign + (size < 7200 ? (size / 60).toFixed(1) + " min" : (size / 3600).toFixed(1) + " h");
}

export function describeStage(stage: TimingStage) {
  return {
    name: names[stage.stage],
    time: stage.at === null ? "Unknown" : stage.at.replace("T", " ").slice(0, 19),
    delay: stage.stage === "published" ? "" : stage.seconds_since_published === null ? "Unknown" : formatSeconds(stage.seconds_since_published),
    warning: stage.out_of_order ? "Earlier than the stage before it. A clock may be wrong." : "",
  };
}
