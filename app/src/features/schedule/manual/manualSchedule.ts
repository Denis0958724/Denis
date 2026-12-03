// Pure helpers for manual 24-hour schedule entry (T-069, offline-first for manual/photo regions).
import type { ScheduleDay, ScheduleSlot, SlotState } from '@/domain/types';
import type { LocationKey } from '@/features/schedule/sync/cache';

export const HOURS_IN_DAY = 24;

export function defaultHourStates(): SlotState[] {
  return Array.from({ length: HOURS_IN_DAY }, () => 'on');
}

/** Tap cycle: on -> off (most common edit) -> maybe -> on. */
export function cycleHourState(state: SlotState): SlotState {
  if (state === 'on') return 'off';
  if (state === 'off') return 'maybe';
  return 'on';
}

function hmToMinutes(hm: string): number {
  const [hStr, mStr] = hm.split(':');
  const h = Number(hStr);
  const m = Number(mStr);
  if (!Number.isFinite(h) || !Number.isFinite(m)) return 0;
  return h * 60 + m;
}

function severity(state: SlotState): number {
  if (state === 'off') return 2;
  if (state === 'maybe') return 1;
  return 0;
}

/** Projects normalized schedule slots into 24 one-hour cells (worst severity wins per hour). */
export function slotsToHourStates(slots: readonly ScheduleSlot[] | undefined): SlotState[] {
  const hours = defaultHourStates();
  if (!slots || slots.length === 0) return hours;
  for (const slot of slots) {
    const startMin = hmToMinutes(slot.start);
    const endMin = hmToMinutes(slot.end);
    if (endMin <= startMin) continue;
    const firstHour = Math.max(0, Math.floor(startMin / 60));
    const lastHour = Math.min(HOURS_IN_DAY - 1, Math.ceil(endMin / 60) - 1);
    for (let h = firstHour; h <= lastHour; h += 1) {
      if (severity(slot.state) > severity(hours[h])) {
        hours[h] = slot.state;
      }
    }
  }
  return hours;
}

function fmtHour(h: number): string {
  return `${String(h).padStart(2, '0')}:00`;
}

/** Collapses 24 hourly cells into contiguous ScheduleSlot intervals covering 00:00..24:00. */
export function hourStatesToSlots(hours: readonly SlotState[]): ScheduleSlot[] {
  const normalized = Array.from({ length: HOURS_IN_DAY }, (_, i) => hours[i] ?? 'on');
  const slots: ScheduleSlot[] = [];
  let start = 0;
  for (let h = 1; h <= HOURS_IN_DAY; h += 1) {
    if (h === HOURS_IN_DAY || normalized[h] !== normalized[start]) {
      slots.push({ start: fmtHour(start), end: fmtHour(h), state: normalized[start] });
      start = h;
    }
  }
  return slots;
}

/** Builds a normalized offline ScheduleDay from 24 hourly cells. */
export function buildManualDay(
  loc: LocationKey,
  date: string,
  hours: readonly SlotState[],
  updatedAtIso: string,
): ScheduleDay {
  const slots = hourStatesToSlots(hours);
  const code = Array.from({ length: HOURS_IN_DAY }, (_, i) => {
    const s = hours[i] ?? 'on';
    return s === 'off' ? '0' : s === 'maybe' ? 'm' : '1';
  }).join('');
  return {
    region: loc.region,
    provider: loc.provider ?? 'manual',
    queue: loc.queue,
    date,
    status: 'schedule',
    kind: 'forecast',
    slots,
    source_url: '',
    fetched_at: updatedAtIso,
    version_hash: `manual:${date}:${code}`,
  };
}

/**
 * Combines official days and locally entered manual days sorted by ISO date.
 * Manual entries take precedence for their date so user edits on manual regions (or missing days)
 * immediately drive Today, Schedule, and the charging planner.
 */
export function mergeScheduleDays(
  official: readonly ScheduleDay[],
  manual: readonly ScheduleDay[],
): ScheduleDay[] {
  if (manual.length === 0) return [...official];
  const byDate = new Map<string, ScheduleDay>();
  for (const day of official) byDate.set(day.date, day);
  for (const day of manual) byDate.set(day.date, day);
  return [...byDate.values()].sort((a, b) => a.date.localeCompare(b.date));
}
