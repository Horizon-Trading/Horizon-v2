// One independently loaded part of a page. A failed refresh keeps the last
// good value and records the error, so one failing endpoint does not blank
// the whole page.
export type Section<T> = { value: T | null; error: string; updatedAt: number | null };

export const emptySection = <T,>(): Section<T> => ({ value: null, error: "", updatedAt: null });

export function applyResult<T>(previous: Section<T>, result: PromiseSettledResult<T>, now: number): Section<T> {
  if (result.status === "fulfilled") return { value: result.value, error: "", updatedAt: now };
  // Cancelled requests (page change, unmount) are not failures.
  if (result.reason instanceof DOMException && result.reason.name === "AbortError") return previous;
  return { ...previous, error: result.reason instanceof Error ? result.reason.message : "Request failed" };
}
