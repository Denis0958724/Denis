import type { ScheduleDay, SlotState } from '../domain/types';
import { MIN_MS, wallToMs } from './time';

export interface RawSlot {
  start: number;
  end: number;
  state: SlotState;
}

/** A run of time with one power state. "maybe" counts as no power for planning. */
export interface Segment {
  start: number;
  end: number;
  on: boolean;
  hasMaybe: boolean;
  /** True when every slot of this segment is "maybe" (a possible outage, not a planned one). */
  allMaybe: boolean;
  /** True when what follows this segment is unknown (horizon or data ends here). */
  openEnd: boolean;
}

/** Converts the slots of all days with an applicable schedule to sorted instants. */
export function collectSlots(days: ScheduleDay[]): RawSlot[] {
  const byDate = new Map<string, ScheduleDay>();
  for (const day of days) {
    if (day.status !== 'schedule') continue;
    const prev = byDate.get(day.date);
    if (!prev || prev.fetched_at < day.fetched_at) byDate.set(day.date, day);
  }
  const slots: RawSlot[] = [];
  for (const day of byDate.values()) {
    for (const slot of day.slots) {
      const start = wallToMs(day.date, slot.start);
      const end = wallToMs(day.date, slot.end);
      if (end > start) slots.push({ start, end, state: slot.state });
    }
  }
  slots.sort((a, b) => a.start - b.start);
  return slots;
}

/**
 * Builds contiguous segments over [from, to] from the schedule. Stops at the first gap in the data,
 * so a day without a published schedule never turns into an invented one.
 * Returns an empty list when the schedule does not cover `from`.
 */
export function buildTimeline(days: ScheduleDay[], from: number, to: number): Segment[] {
  const slots = collectSlots(days);
  const pieces: { start: number; end: number; on: boolean; maybe: boolean }[] = [];
  let cursor = from;
  for (const slot of slots) {
    if (slot.end <= cursor) continue;
    if (slot.start > cursor + MIN_MS) break;
    const start = Math.max(slot.start, cursor);
    const end = Math.min(slot.end, to);
    if (end <= start) continue;
    pieces.push({ start, end, on: slot.state === 'on', maybe: slot.state === 'maybe' });
    cursor = end;
    if (cursor >= to) break;
  }
  const merged: Segment[] = [];
  for (const piece of pieces) {
    const last = merged[merged.length - 1];
    if (last && last.on === piece.on && last.end === piece.start) {
      last.end = piece.end;
      last.hasMaybe = last.hasMaybe || piece.maybe;
      last.allMaybe = last.allMaybe && piece.maybe;
    } else {
      merged.push({ start: piece.start, end: piece.end, on: piece.on, hasMaybe: piece.maybe, allMaybe: piece.maybe, openEnd: false });
    }
  }
  if (merged.length > 0) merged[merged.length - 1].openEnd = true;
  return merged;
}

export interface PowerStatus {
  state: SlotState | 'unknown';
  /** Start of the current run of the same state, or null if unknown. */
  since: number | null;
  /** End of the current run, or null when the known schedule ends before the state changes. */
  until: number | null;
  /** The first change after now, if the schedule shows one. */
  next: { state: SlotState; at: number } | null;
  /** End of the known schedule, or null when there is none. */
  dataEndsAt: number | null;
}

/** Current power state according to the schedule, for the status and timer on the main screen. */
export function getPowerStatus(days: ScheduleDay[], now: number): PowerStatus {
  const slots = collectSlots(days);
  const runs: RawSlot[] = [];
  for (const slot of slots) {
    const last = runs[runs.length - 1];
    if (last && last.state === slot.state && Math.abs(last.end - slot.start) <= MIN_MS) {
      last.end = slot.end;
    } else {
      runs.push({ ...slot });
    }
  }
  const dataEndsAt = runs.length > 0 ? runs[runs.length - 1].end : null;
  const index = runs.findIndex((r) => r.start <= now && now < r.end);
  if (index < 0) {
    return { state: 'unknown', since: null, until: null, next: null, dataEndsAt };
  }
  const current = runs[index];
  const following = runs[index + 1];
  const contiguous = following !== undefined && Math.abs(following.start - current.end) <= MIN_MS;
  return {
    state: current.state,
    since: current.start,
    until: contiguous ? current.end : null,
    next: contiguous && following ? { state: following.state, at: following.start } : null,
    dataEndsAt,
  };
}
