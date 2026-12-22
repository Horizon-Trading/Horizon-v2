export type Point = { date: string; value: number | null };

const time = (date: string) => Date.parse(date + "T00:00:00Z");

// Position of a date from 0 (first) to 1 (last), so gaps in time look like gaps.
export function positions(dates: string[]): number[] {
  const first = time(dates[0]), span = time(dates[dates.length - 1]) - first;
  return dates.map(date => span ? (time(date) - first) / span : 0);
}

// Round tick values that cover the data, at most about six of them.
export function ticks(values: number[]): number[] {
  const low = Math.min(...values), high = Math.max(...values);
  const rough = (high - low || Math.abs(high) || 1) / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map(factor => factor * power).find(size => size >= rough)!;
  const start = Math.floor(low / step + 1e-9), end = Math.max(start + 1, Math.ceil(high / step - 1e-9));
  return Array.from({ length: end - start + 1 }, (_, index) => Number(((start + index) * step).toPrecision(12)));
}

// Runs of points that may be joined by a line. A run ends at a missing value and
// wherever a day in `breaks` falls between two points.
export function segments(points: Point[], breaks: string[] = []): number[][] {
  const runs: number[][] = [];
  let run: number[] = [];
  points.forEach((point, index) => {
    const previous = points[index - 1];
    if (run.length && (point.value === null || breaks.some(date => date > previous.date && date < point.date))) {
      runs.push(run);
      run = [];
    }
    if (point.value !== null) run.push(index);
  });
  return run.length ? [...runs, run] : runs;
}
