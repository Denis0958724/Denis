import { toSpans, type Span } from '@/components/ui/slots';
import type { ScheduleDay, ScheduleSlot, ScheduleStatus } from '@/domain/types';
import type { Language } from '@/features/settings/store';
import { kyivToday, kyivTomorrow } from '@/features/today/time';
import { formatClockMinutes } from '@/i18n/format';

export type ScheduleSegment = 'today' | 'tomorrow' | 'week';

export interface DaySummary {
  onMin: number;
  offMin: number;
  maybeMin: number;
}

export interface HistoryVersion {
  version_hash: string;
  fetched_at: string;
  last_seen_at: string;
  status: ScheduleStatus;
  slots: ScheduleSlot[];
  is_current: boolean;
}

export function summarizeSpans(spans: Span[]): DaySummary {
  let onMin = 0;
  let offMin = 0;
  let maybeMin = 0;
  for (const s of spans) {
    const dur = Math.max(0, s.end - s.start);
    if (s.state === 'on') onMin += dur;
    else if (s.state === 'off') offMin += dur;
    else maybeMin += dur;
  }
  return { onMin, offMin, maybeMin };
}

/**
 * Returns non-on spans from `previousSlots` that differ from `currentSlots`,
 * so changed outage intervals can be shown struck through once.
 */
export function diffChangedOutageSpans(
  currentSlots: ScheduleSlot[],
  previousSlots?: ScheduleSlot[] | null,
): Span[] {
  if (!previousSlots?.length) return [];
  const currSpans = toSpans(currentSlots).filter((s) => s.state !== 'on');
  const prevSpans = toSpans(previousSlots).filter((s) => s.state !== 'on');
  const currKeys = new Set(currSpans.map((s) => `${s.start}-${s.end}-${s.state}`));
  return prevSpans.filter((s) => !currKeys.has(`${s.start}-${s.end}-${s.state}`));
}

export function formatSpanRange(span: Pick<Span, 'start' | 'end'>): string {
  return `${formatClockMinutes(span.start)} – ${formatClockMinutes(span.end)}`;
}

export function pickPreviousSlotsFromHistory(
  day: ScheduleDay,
  versions?: HistoryVersion[],
): ScheduleSlot[] | null {
  if (day.previous_slots && day.previous_slots.length > 0) {
    return day.previous_slots;
  }
  if (!versions || versions.length < 2) return null;
  const previous = versions[versions.length - 2];
  return previous?.slots?.length ? previous.slots : null;
}

export function pickDayForSegment(
  days: ScheduleDay[],
  segment: 'today' | 'tomorrow',
  nowMs: number,
): { day: ScheduleDay | null; targetDate: string } {
  const targetDate = segment === 'today' ? kyivToday(nowMs) : kyivTomorrow(nowMs);
  const day = days.find((d) => d.date === targetDate) ?? null;
  return { day, targetDate };
}

const MONTHS_UK = [
  'січ.',
  'лют.',
  'бер.',
  'квіт.',
  'трав.',
  'черв.',
  'лип.',
  'серп.',
  'вер.',
  'жовт.',
  'лист.',
  'груд.',
];

const MONTHS_EN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export function formatShortDate(dateIso: string, lang: Language): string {
  const parts = dateIso.split('-').map((n) => parseInt(n, 10));
  if (parts.length !== 3 || parts.some((n) => Number.isNaN(n))) return dateIso;
  const [, month, day] = parts;
  const idx = month - 1;
  if (lang === 'uk') {
    const mName = MONTHS_UK[idx] ?? String(month);
    return `${day} ${mName}`;
  }
  const mName = MONTHS_EN[idx] ?? String(month);
  return `${mName} ${day}`;
}

/**
 * Title of a day whose schedule the operator has not published yet (BUG-028): the Tomorrow tab and the
 * week view used to say "today's schedule is not published" for any day.
 */
export function waitingTitle(
  targetDate: string,
  nowMs: number,
  lang: Language,
): { key: string; params?: Record<string, string> } {
  if (targetDate === kyivToday(nowMs)) return { key: 'schedule.waitingToday' };
  if (targetDate === kyivTomorrow(nowMs)) return { key: 'schedule.waitingTomorrow' };
  return { key: 'schedule.waitingDate', params: { date: formatShortDate(targetDate, lang) } };
}
