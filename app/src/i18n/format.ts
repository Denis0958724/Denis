// Locale-aware formatting for numbers, times and durations (02_ДИЗАЙН.md, section 8).
import type { Language } from '@/features/settings/store';

const NBSP = '\u00A0';

export function formatPercent(share: number, lang: Language): string {
  const value = Math.round(Math.min(1, Math.max(0, share)) * 100);
  return lang === 'uk' ? `${value}${NBSP}%` : `${value}%`;
}

/** Local wall-clock time HH:MM (the "last synced at" line in Settings). */
export function formatTime(date: Date): string {
  return `${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
}

export function pad2(n: number): string {
  return n < 10 ? `0${n}` : String(n);
}

/** Minutes since midnight to "HH:MM"; 1440 is shown as "24:00". */
export function formatClockMinutes(minutes: number): string {
  const m = Math.max(0, Math.min(1440, Math.round(minutes)));
  return `${pad2(Math.floor(m / 60))}:${pad2(m % 60)}`;
}

/** Duration in minutes: "2 год 10 хв" / "2 h 10 min". */
export function formatDuration(totalMinutes: number, lang: Language): string {
  const m = Math.max(0, Math.round(totalMinutes));
  const h = Math.floor(m / 60);
  const rest = m % 60;
  const hu = lang === 'uk' ? 'год' : 'h';
  const mu = lang === 'uk' ? 'хв' : 'min';
  if (h === 0) return `${rest}${NBSP}${mu}`;
  if (rest === 0) return `${h}${NBSP}${hu}`;
  return `${h}${NBSP}${hu} ${rest}${NBSP}${mu}`;
}

/** Countdown for the big timer: "2:14" (hours:minutes). */
export function formatCountdown(totalMinutes: number): string {
  const m = Math.max(0, Math.floor(totalMinutes));
  return `${Math.floor(m / 60)}:${pad2(m % 60)}`;
}

/** "HH:MM" -> minutes since midnight; "24:00" -> 1440. */
export function parseClock(hhmm: string): number {
  const [h, m] = hhmm.split(':').map((x) => parseInt(x, 10));
  return (h || 0) * 60 + (m || 0);
}
