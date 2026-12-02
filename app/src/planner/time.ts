// Europe/Kyiv time helpers with no tz dependency.

const HOUR_MS = 3_600_000;
const MIN_MS = 60_000;

const transitions = new Map<number, [start: number, end: number]>();

/** Last Sunday of the month at 01:00 UTC, when the EU (and Ukraine) switch the clocks. */
function lastSundayUtc(year: number, month: number): number {
  const lastDay = new Date(Date.UTC(year, month + 1, 0));
  return Date.UTC(year, month, lastDay.getUTCDate() - lastDay.getUTCDay(), 1, 0, 0);
}

/**
 * Offset of Europe/Kyiv from UTC at the given instant, in minutes: 180 in summer time, 120 otherwise.
 * Computed from the EU rules instead of Intl, which is slow (about 0.2 ms a call) and not complete on every
 * phone. The planner calls this hundreds of times per plan. A test compares it with Intl on thousands of instants.
 */
export function kyivOffsetMin(ms: number): number {
  const year = new Date(ms).getUTCFullYear();
  let pair = transitions.get(year);
  if (!pair) {
    pair = [lastSundayUtc(year, 2), lastSundayUtc(year, 9)];
    transitions.set(year, pair);
  }
  return ms >= pair[0] && ms < pair[1] ? 180 : 120;
}
/** Converts a Kyiv wall-clock date ("YYYY-MM-DD") and time ("HH:MM", "24:00" allowed) to an instant. */
export function wallToMs(date: string, hm: string): number {
  const [y, m, d] = date.split('-').map(Number);
  const [h, mi] = hm.split(':').map(Number);
  const naive = Date.UTC(y, m - 1, d, h, mi);
  let guess = naive - kyivOffsetMin(naive) * MIN_MS;
  guess = naive - kyivOffsetMin(guess) * MIN_MS;
  return guess;
}

function pad(n: number): string {
  return n < 10 ? `0${n}` : String(n);
}

function localParts(ms: number): { y: number; mo: number; d: number; h: number; mi: number; s: number; off: number } {
  const off = kyivOffsetMin(ms);
  const local = new Date(ms + off * MIN_MS);
  return {
    y: local.getUTCFullYear(),
    mo: local.getUTCMonth() + 1,
    d: local.getUTCDate(),
    h: local.getUTCHours(),
    mi: local.getUTCMinutes(),
    s: local.getUTCSeconds(),
    off,
  };
}

/** "YYYY-MM-DD" in Europe/Kyiv. */
export function kyivDate(ms: number): string {
  const p = localParts(ms);
  return `${p.y}-${pad(p.mo)}-${pad(p.d)}`;
}

/** "HH:MM" in Europe/Kyiv. */
export function fmtHm(ms: number): string {
  const p = localParts(ms);
  return `${pad(p.h)}:${pad(p.mi)}`;
}

/** ISO 8601 with the Kyiv offset, for example "2026-12-05T13:02:11+02:00". */
export function fmtIso(ms: number): string {
  const p = localParts(ms);
  const sign = p.off < 0 ? '-' : '+';
  const abs = Math.abs(p.off);
  return `${p.y}-${pad(p.mo)}-${pad(p.d)}T${pad(p.h)}:${pad(p.mi)}:${pad(p.s)}${sign}${pad(Math.floor(abs / 60))}:${pad(abs % 60)}`;
}

export function parseIso(iso: string): number {
  const ms = Date.parse(iso);
  if (Number.isNaN(ms)) throw new Error(`Invalid ISO time: ${iso}`);
  return ms;
}

function dayNumber(date: string): number {
  const [y, m, d] = date.split('-').map(Number);
  return Math.round(Date.UTC(y, m - 1, d) / 86_400_000);
}

/**
 * Parameters for a time shown to the user. `time` is "HH:MM" in Kyiv; `context` is set when the moment
 * is not today, so the text can say "tomorrow" (i18next picks the key with the `_tomorrow` or `_later`
 * suffix; the planner itself knows no language).
 */
export function whenParams(ms: number, nowMs: number): { time: string; context?: 'tomorrow' | 'later' } {
  const days = dayNumber(kyivDate(ms)) - dayNumber(kyivDate(nowMs));
  const time = fmtHm(ms);
  if (days <= 0) return { time };
  return { time, context: days === 1 ? 'tomorrow' : 'later' };
}
export { HOUR_MS, MIN_MS };
