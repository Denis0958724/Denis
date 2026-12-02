// Europe/Kyiv time helpers built on Intl, so the planner has no tz dependency.

const HOUR_MS = 3_600_000;
const MIN_MS = 60_000;

let formatter: Intl.DateTimeFormat | null = null;

function getFormatter(): Intl.DateTimeFormat {
  if (formatter) return formatter;
  const options: Intl.DateTimeFormatOptions = {
    hourCycle: 'h23',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  };
  try {
    formatter = new Intl.DateTimeFormat('en-US', { ...options, timeZone: 'Europe/Kyiv' });
  } catch {
    formatter = new Intl.DateTimeFormat('en-US', { ...options, timeZone: 'Europe/Kiev' });
  }
  return formatter;
}

/** Offset of Europe/Kyiv from UTC at the given instant, in minutes. */
export function kyivOffsetMin(ms: number): number {
  const parts = getFormatter().formatToParts(new Date(ms));
  const get = (type: string): number => Number(parts.find((p) => p.type === type)?.value ?? 0);
  const asUtc = Date.UTC(
    get('year'),
    get('month') - 1,
    get('day'),
    get('hour') % 24,
    get('minute'),
    get('second'),
  );
  return Math.round((asUtc - Math.floor(ms / 1000) * 1000) / MIN_MS);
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

export { HOUR_MS, MIN_MS };
