"use client";
import { useState, type KeyboardEvent, type PointerEvent } from "react";
import { positions, segments, ticks } from "@/lib/chart";
import { day } from "@/lib/performance";

type Series = { name: string; color: string; values: (number | null)[] };

// Percent lines over time. The readout above the plot follows the pointer or the
// arrow keys; the table holds every value.
export default function TimeChart({ title, dates, series, breaks = [], format }: {
  title: string; dates: string[]; series: Series[]; breaks?: string[]; format: (value: number) => string }) {
  const [chosen, setChosen] = useState<number | null>(null);
  const known = series.flatMap(line => line.values.filter((value): value is number => value !== null));
  if (dates.length < 2 || known.length < 2) return <p>Not enough recorded days to draw “{title}”.</p>;
  const active = Math.min(chosen ?? dates.length - 1, dates.length - 1);
  const xs = positions(dates), marks = ticks(known), low = marks[0], high = marks[marks.length - 1];
  const x = (index: number) => xs[index] * 100, y = (value: number) => (high - value) / (high - low) * 100;

  function follow(event: PointerEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect(), at = (event.clientX - box.left) / box.width;
    setChosen(xs.reduce((best, value, index) => Math.abs(value - at) < Math.abs(xs[best] - at) ? index : best, 0));
  }
  function step(event: KeyboardEvent) {
    const next = { ArrowLeft: active - 1, ArrowRight: active + 1, Home: 0, End: dates.length - 1 }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    setChosen(Math.max(0, Math.min(dates.length - 1, next)));
  }

  return <figure className="chart space-y-2">
    <figcaption className="font-semibold">{title}</figcaption>
    <p className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
      <span>{day(dates[active])}</span>
      {series.map(line => { const value = line.values[active]; return <span key={line.name} className="inline-flex items-center gap-2">
        <span aria-hidden className="inline-block h-0.5 w-4" style={{ background: line.color }} />
        {line.name} <strong className="tabular-nums">{value === null ? "No value" : format(value)}</strong></span>; })}
    </p>
    <div className="flex h-56 gap-2 text-xs">
      <div aria-hidden className="relative w-12 shrink-0 text-right tabular-nums">
        {marks.map(mark => <span key={mark} className="absolute right-0 -translate-y-1/2" style={{ top: y(mark) + "%" }}>{format(mark)}</span>)}
      </div>
      <div className="relative min-w-0 flex-1 touch-pan-y" tabIndex={0} role="slider" aria-label={title + ": choose a day"}
        aria-valuemin={0} aria-valuemax={dates.length - 1} aria-valuenow={active}
        aria-valuetext={day(dates[active]) + ". " + series.map(line => line.name + " " + (line.values[active] === null ? "no value" : format(line.values[active]!))).join(". ")}
        onPointerMove={follow} onPointerDown={follow} onPointerLeave={() => setChosen(null)} onKeyDown={step}>
        <svg aria-hidden viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 h-full w-full overflow-visible">
          {marks.map(mark => <line key={mark} x1="0" x2="100" y1={y(mark)} y2={y(mark)} stroke="var(--chart-grid)" vectorEffect="non-scaling-stroke" />)}
          <line x1={x(active)} x2={x(active)} y1="0" y2="100" stroke="var(--chart-muted)" vectorEffect="non-scaling-stroke" />
          {series.map(line => segments(dates.map((date, index) => ({ date, value: line.values[index] })), breaks).map(run =>
            <polyline key={line.name + run[0]} fill="none" stroke={line.color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke"
              points={(run.length > 1 ? run : [run[0], run[0]]).map(index => x(index) + "," + y(line.values[index]!)).join(" ")} />))}
        </svg>
        {series.map(line => { const value = line.values[active]; return value !== null && <span key={line.name} aria-hidden
          className="pointer-events-none absolute h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-[var(--background)]"
          style={{ background: line.color, left: x(active) + "%", top: y(value) + "%" }} />; })}
      </div>
    </div>
    <div aria-hidden className="ml-14 flex justify-between text-xs"><span>{day(dates[0])}</span><span>{day(dates[dates.length - 1])}</span></div>
    <details className="text-sm"><summary className="cursor-pointer">Show values as a table</summary>
      <div className="max-h-72 overflow-auto"><table className="w-full text-left tabular-nums"><thead><tr><th>Day</th>{series.map(line => <th key={line.name}>{line.name}</th>)}</tr></thead>
        <tbody>{dates.map((date, index) => <tr className="border-t" key={date}><td className="py-1">{day(date)}</td>
          {series.map(line => <td key={line.name}>{line.values[index] === null ? "No value" : format(line.values[index]!)}</td>)}</tr>)}</tbody></table></div>
    </details>
  </figure>;
}
