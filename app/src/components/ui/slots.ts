import type { ScheduleSlot, SlotState } from '@/domain/types';
import { formatClockMinutes, parseClock } from '@/i18n/format';

export interface Span {
  start: number;
  end: number;
  state: SlotState;
}

/** Slots as minute spans, sorted, clipped to the day, with neighbours of the same state merged. */
export function toSpans(slots: ScheduleSlot[]): Span[] {
  const spans = slots
    .map((s) => ({ start: parseClock(s.start), end: parseClock(s.end), state: s.state }))
    .map((s) => ({ ...s, start: Math.max(0, s.start), end: Math.min(1440, s.end) }))
    .filter((s) => s.end > s.start)
    .sort((a, b) => a.start - b.start);
  const merged: Span[] = [];
  for (const s of spans) {
    const last = merged[merged.length - 1];
    if (last && last.state === s.state && last.end >= s.start) last.end = Math.max(last.end, s.end);
    else merged.push({ ...s });
  }
  return merged;
}

export function stateAt(spans: Span[], minute: number): SlotState | null {
  for (const s of spans) if (minute >= s.start && minute < s.end) return s.state;
  return null;
}

export type Translate = (key: string, params?: Record<string, string | number>) => string;

/** Screen reader text for a day strip, for example "Світла не буде з 16:00 до 20:00". */
export function describeSpans(spans: Span[], t: Translate): string {
  const parts: string[] = [];
  for (const s of spans) {
    if (s.state === 'on') continue;
    const params = { start: formatClockMinutes(s.start), end: formatClockMinutes(s.end) };
    parts.push(t(s.state === 'off' ? 'dayStrip.offWindow' : 'dayStrip.maybeWindow', params));
  }
  if (!parts.length) return t('dayStrip.allOn');
  return parts.join('. ');
}
