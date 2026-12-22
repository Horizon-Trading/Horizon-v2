import type { Json } from "@/types/database.types";
import type { Point } from "./chart";
import type { Signal } from "./types/Signal";

export type Fill = { side: string; at: string; quantity: number; price: number };
export type ChartEvent = { kind: "news" | "signal" | "buy" | "sell"; time: number; label: string; price: number | null };
export type EventChartData = { points: (Point & { time: number })[]; events: ChartEvent[]; start: number; end: number };

const hour = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "numeric", hourCycle: "h23" });

// 4 pm in New York on this day, whatever the clock change does.
export function closingTime(date: string): number {
  const guess = Date.parse(date + "T20:00:00Z");  // 4 pm in summer, 3 pm in winter
  return guess + (16 - Number(hour.format(guess))) * 3600_000;
}

const calendar = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" });
export const newYorkDay = (time: number) => calendar.format(time);

const record = (value: unknown): Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : {};
const list = (value: unknown): Record<string, unknown>[] => Array.isArray(value) ? value.map(record).filter(item => typeof item.date === "string") : [];
const money = (value: number) => value.toLocaleString("en-US", { style: "currency", currency: "USD" });

// Daily closes around a signal and what happened when. A market session without
// a price stays in the list as null, so the chart can leave a gap.
export function eventChart(signal: Pick<Signal, "created_at" | "news_event" | "market_snapshot" | "outcome">, fills: Fill[]): EventChartData | null {
  const features = record(signal.market_snapshot?.feature_data as Json | undefined), outcome = signal.outcome;
  const closes = new Map<string, number | null>();
  const add = (date: unknown, close: unknown) => closes.set(String(date), typeof close === "number" && Number.isFinite(close) ? close : closes.get(String(date)) ?? null);
  // The benchmark tells on which days the market was open. Before its first day a
  // missing price could not be noticed, so earlier prices are left out.
  const market = list(features.benchmark_bars);
  market.forEach(bar => add(bar.date, null));
  list(features.bars).filter(bar => market.length > 0 && String(bar.date) >= String(market[0].date)).forEach(bar => add(bar.date, bar.close));
  if (outcome?.session_prices) list(outcome.session_prices).forEach(bar => add(bar.date, bar.close));
  else if (outcome?.reference_date && outcome.outcome_date) {
    // Measured before daily prices were kept: only the last close is known.
    add(outcome.reference_date, null);
    add(outcome.outcome_date, outcome.outcome_price);
  }
  const points = [...closes].sort(([a], [b]) => a < b ? -1 : 1).map(([date, value]) => ({ date, value, time: closingTime(date) }));
  if (points.filter(point => point.value !== null).length < 2) return null;

  const events: ChartEvent[] = [{ kind: "signal", time: Date.parse(signal.created_at), label: "Signal available", price: null }];
  if (signal.news_event) events.push({ kind: "news", time: Date.parse(signal.news_event.published_at), label: "News published", price: null });
  for (const fill of fills) {
    events.push({ kind: fill.side === "buy" ? "buy" : "sell", time: Date.parse(fill.at), price: fill.price,
      label: (fill.side === "buy" ? "Simulated buy: " : "Simulated sale: ") + fill.quantity + " at " + money(fill.price) });
  }
  const order = { news: 0, signal: 1, buy: 2, sell: 3 };
  events.sort((a, b) => a.time - b.time || order[a.kind] - order[b.kind]);
  const times = [...points.map(point => point.time), ...events.map(event => event.time)];
  return { points, events, start: Math.min(...times), end: Math.max(...times) };
}

// Same form as the timing table: UTC, to the second.
export const utc = (time: number) => new Date(time).toISOString().slice(0, 19).replace("T", " ");
