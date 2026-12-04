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

/** Returns true when a ScheduleDay was created via local manual entry (including legacy saved rows). */
export function isManualDay(day: ScheduleDay | null | undefined): boolean {
  return Boolean(day && (day.kind === 'manual' || day.version_hash.startsWith('manual:')));
}

/**
 * True for any day that belongs to the user, not to the operator: hand-entered or imported from a
 * photo (T-089). Local days never show the official "changed" marker and win over stale official data.
 */
export function isLocalDay(day: ScheduleDay | null | undefined): boolean {
  return Boolean(
    day &&
      (isManualDay(day) ||
        day.kind === 'photo' ||
        day.version_hash.startsWith('photo:')),
  );
}

/** Returns true when any slot starts or ends on a non-whole hour (e.g. :30). */
export function hasSubHourSlots(slots: readonly ScheduleSlot[] | undefined): boolean {
  if (!slots || slots.length === 0) return false;
  return slots.some((slot) => !slot.start.endsWith(':00') || !slot.end.endsWith(':00'));
}

/** Exact equality check on normalized schedule slots. */
export function slotsEqual(a: readonly ScheduleSlot[], b: readonly ScheduleSlot[]): boolean {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i += 1) {
    if (a[i].start !== b[i].start || a[i].end !== b[i].end || a[i].state !== b[i].state) {
      return false;
    }
  }
  return true;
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
    kind: 'manual',
    slots,
    source_url: '',
    fetched_at: updatedAtIso,
    version_hash: `manual:${date}:${code}`,
  };
}

export interface MergeScheduleOptions {
  /** When true (auto-coverage region), newer official schedules and emergency notices supersede manual days. */
  isAutoRegion?: boolean;
}

function officialTimestampMs(day: ScheduleDay): number {
  const changed = day.changed_at ? Date.parse(day.changed_at) : Number.NaN;
  const fetched = Date.parse(day.fetched_at);
  if (Number.isFinite(changed) && Number.isFinite(fetched)) return Math.max(changed, fetched);
  return Number.isFinite(changed) ? changed : fetched;
}

/**
 * Combines official days and locally entered manual days sorted by ISO date.
 * - On manual/photo regions (or when no official schedule exists), manual entries always apply.
 * - On auto regions: official emergency status always wins, and any official schedule updated/fetched
 *   after the manual entry automatically supersedes the stale manual day so users never stay stuck on
 *   outdated manual data after the operator publishes or updates the schedule.
 */
export function mergeScheduleDays(
  official: readonly ScheduleDay[],
  manual: readonly ScheduleDay[],
  options: MergeScheduleOptions = {},
): ScheduleDay[] {
  if (manual.length === 0) return [...official];
  const byDate = new Map<string, ScheduleDay>();
  for (const day of official) byDate.set(day.date, day);
  for (const day of manual) {
    const existing = byDate.get(day.date);
    if (options.isAutoRegion && existing) {
      if (existing.status === 'emergency') continue;
      if (existing.status === 'schedule') {
        const officialMs = officialTimestampMs(existing);
        const manualMs = Date.parse(day.fetched_at);
        if (Number.isFinite(officialMs) && Number.isFinite(manualMs) && officialMs > manualMs) {
          continue;
        }
      }
    }
    byDate.set(day.date, day);
  }
  return [...byDate.values()].sort((a, b) => a.date.localeCompare(b.date));
}

/**
 * Returns true when the currently active day is a manual entry AND an official schedule
 * exists for the same date with different slots (so the UI can offer switching back to official).
 */
export function hasOfficialScheduleConflict(
  official: readonly ScheduleDay[],
  activeDay: ScheduleDay | null | undefined,
): boolean {
  if (!isLocalDay(activeDay) || !activeDay) return false;
  const off = official.find((d) => d.date === activeDay.date);
  if (!off || off.status !== 'schedule') return false;
  return !slotsEqual(off.slots, activeDay.slots);
}
