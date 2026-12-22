"use client";
import { useState, type KeyboardEvent, type PointerEvent } from "react";
import { segments, ticks } from "@/lib/chart";
import { newYorkDay, utc, type ChartEvent, type EventChartData } from "@/lib/eventChart";
import { day } from "@/lib/performance";

const SYMBOL = { news: "●", signal: "◆", buy: "▲", sell: "▼" };
const money = (value: number) => value.toLocaleString("en-US", { style: "currency", currency: "USD" });

// Daily closes with the news, the signal and any simulated fills marked in time.
// The list and the table below hold the same facts as text.
export default function EventChart({ data, ticker }: { data: EventChartData; ticker: string }) {
  const { points, events, start, end } = data;
  const [chosen, setChosen] = useState<number | null>(null);
  const active = points[Math.min(chosen ?? points.length - 1, points.length - 1)], index = points.indexOf(active);
  const marks = ticks([...points.flatMap(point => point.value ?? []), ...events.flatMap(event => event.price ?? [])]);
  const low = marks[0], high = marks[marks.length - 1];
  const x = (time: number) => (time - start) / (end - start) * 100, y = (value: number) => (high - value) / (high - low) * 100;
  const missing = points.filter(point => point.value === null);
  const lanes = events.filter(event => event.price === null);

  function follow(event: PointerEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect(), at = (event.clientX - box.left) / box.width * 100;
    setChosen(points.reduce((best, point, position) => Math.abs(x(point.time) - at) < Math.abs(x(points[best].time) - at) ? position : best, 0));
  }
  function step(event: KeyboardEvent) {
    const next = { ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: points.length - 1 }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    setChosen(Math.max(0, Math.min(points.length - 1, next)));
  }
  // The label sits on the side of its marker that has more room.
  const lane = (event: ChartEvent) => x(event.time) > 50 ? { right: 100 - x(event.time) + "%", transform: "translateX(0.4rem)" }
    : { left: x(event.time) + "%", flexDirection: "row-reverse" as const, transform: "translateX(-0.4rem)" };

  return <figure className="space-y-2">
    <figcaption className="font-semibold">Daily closing price of {ticker}</figcaption>
    <p className="text-sm">{day(active.date)}: <strong className="tabular-nums">{active.value === null ? "No price" : money(active.value)}</strong></p>
    <div className="ml-16 text-xs" aria-hidden>{lanes.map(event => <div key={event.kind} className="relative h-5">
      <span className="absolute flex items-center gap-1 whitespace-nowrap" style={lane(event)}><span>{event.label}</span><span className="w-[0.8rem] text-center">{SYMBOL[event.kind]}</span></span></div>)}</div>
    <div className="flex h-56 gap-2 text-xs">
      <div aria-hidden className="relative w-14 shrink-0 text-right tabular-nums">
        {marks.map(mark => <span key={mark} className="absolute right-0 -translate-y-1/2" style={{ top: y(mark) + "%" }}>{money(mark)}</span>)}
      </div>
      <div className="relative min-w-0 flex-1 touch-pan-y" tabIndex={0} role="slider" aria-label="Closing price: choose a day" aria-valuemin={0} aria-valuemax={points.length - 1}
        aria-valuenow={index} aria-valuetext={day(active.date) + ": " + (active.value === null ? "no price" : money(active.value))}
        onPointerMove={follow} onPointerDown={follow} onPointerLeave={() => setChosen(null)} onKeyDown={step}>
        <svg aria-hidden viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 h-full w-full overflow-visible">
          {marks.map(mark => <line key={mark} x1="0" x2="100" y1={y(mark)} y2={y(mark)} stroke="var(--chart-grid)" vectorEffect="non-scaling-stroke" />)}
          {lanes.map(event => <line key={event.kind} x1={x(event.time)} x2={x(event.time)} y1="0" y2="100" stroke="currentColor" strokeDasharray={event.kind === "news" ? "2 4" : undefined} vectorEffect="non-scaling-stroke" />)}
          {segments(points).map(run => <polyline key={run[0]} fill="none" stroke="var(--chart-1)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke"
            points={(run.length > 1 ? run : [run[0], run[0]]).map(at => x(points[at].time) + "," + y(points[at].value!)).join(" ")} />)}
        </svg>
        {active.value !== null && <span aria-hidden className="pointer-events-none absolute h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-[var(--chart-1)] ring-2 ring-[var(--background)]"
          style={{ left: x(active.time) + "%", top: y(active.value) + "%" }} />}
        {missing.map(point => <span key={point.date} aria-hidden className="pointer-events-none absolute bottom-0 -translate-x-1/2" style={{ left: x(point.time) + "%" }}>×</span>)}
        {events.map((event, position) => event.price !== null && <span key={position} aria-hidden className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2 text-base text-[var(--chart-2)]"
          style={{ left: x(event.time) + "%", top: y(event.price) + "%" }}>{SYMBOL[event.kind]}</span>)}
      </div>
    </div>
    <div aria-hidden className="ml-16 flex justify-between text-xs"><span>{day(newYorkDay(start))}</span><span>{day(newYorkDay(end))}</span></div>
    <ul className="space-y-1 text-sm">{events.map((event, position) => <li key={position}><span aria-hidden className="inline-block w-5">{SYMBOL[event.kind]}</span>{event.label}, {utc(event.time)} UTC</li>)}
      {missing.length > 0 && <li><span aria-hidden className="inline-block w-5">×</span>No price on {missing.map(point => day(point.date)).join("; ")}. The line has a gap there.</li>}</ul>
    <p className="text-xs">Each close is drawn at 4 pm New York time.</p>
    <details className="text-sm"><summary className="cursor-pointer">Show prices as a table</summary>
      <div className="max-h-72 overflow-auto"><table className="w-full text-left tabular-nums"><thead><tr><th>Day</th><th>Close</th></tr></thead>
        <tbody>{points.map(point => <tr className="border-t" key={point.date}><td className="py-1">{day(point.date)}</td><td>{point.value === null ? "No price" : money(point.value)}</td></tr>)}</tbody></table></div>
    </details>
  </figure>;
}
