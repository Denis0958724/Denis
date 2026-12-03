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
  /** When the segment is cut by the horizon but the schedule shows where it really ends: that moment. */
  fullEnd?: number;
}

/** Converts the slots of all days with an applicable schedule to sorted instants. */
export function collectSlots(days: ScheduleDay[]): RawSlot[] {
  const byDate = new Map<string, ScheduleDay>();
  for (const day of days) {
    if (day.status !== 'schedule') continue;
    const prev = byDate.get(day.date);
    // Compare instants, not strings: offsets differ across a daylight saving change.
    if (!prev || Date.parse(prev.fetched_at) < Date.parse(day.fetched_at)) byDate.set(day.date, day);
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
export function buildTimeline(days: ScheduleDay[], from: number, to: number, lookaheadMs = 0): Segment[] {
  const limit = to + lookaheadMs;
  const slots = collectSlots(days);
  const pieces: { start: number; end: number; on: boolean; maybe: boolean }[] = [];
  let cursor = from;
  for (const slot of slots) {
    if (slot.end <= cursor) continue;
    if (slot.start > cursor + MIN_MS) break;
    const start = Math.max(slot.start, cursor);
    const end = Math.min(slot.end, limit);
    if (end <= start) continue;
    pieces.push({ start, end, on: slot.state === 'on', maybe: slot.state === 'maybe' });
    cursor = end;
    if (cursor >= limit) break;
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
  // Cut at the horizon. The real end of the last window is kept when the schedule shows it.
  const clipped: Segment[] = [];
  for (const seg of merged) {
    if (seg.start >= to) break;
    if (seg.end > to) {
      const known = seg.end < limit;
      clipped.push({ ...seg, end: to, ...(known ? { fullEnd: seg.end } : {}) });
    } else {
      clipped.push(seg);
    }
  }
  if (clipped.length > 0) clipped[clipped.length - 1].openEnd = true;
  return clipped;
}

export interface PowerStatus {
  state: SlotState | 'unknown';
  /** Start of the current run of the same state, or null if unknown. */
  since: number | null;
  /** End of the current run, or null when the known schedule ends before the state changes. */
  until: number | null;
  /** The first change after now, if the schedule shows one. */
  next: { state: SlotState; at: number } | null;
  /** When the light is next due: the start of the first "on" run after now (null if unknown or already on). */
  nextOn: number | null;
  /** When the next outage may start: the start of the first "off" or "maybe" run after now (null if none in the data). */
  nextNotOn: { state: SlotState; at: number } | null;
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
    return { state: 'unknown', since: null, until: null, next: null, nextOn: null, nextNotOn: null, dataEndsAt };
  }
  const current = runs[index];
  const following = runs[index + 1];
  const contiguous = following !== undefined && Math.abs(following.start - current.end) <= MIN_MS;
  let nextOn: number | null = null;
  let nextNotOn: { state: SlotState; at: number } | null = null;
  for (let k = index + 1; k < runs.length; k++) {
    if (Math.abs(runs[k].start - runs[k - 1].end) > MIN_MS) break;
    if (runs[k].state === 'on') {
      if (nextOn === null) nextOn = runs[k].start;
    } else if (nextNotOn === null) {
      nextNotOn = { state: runs[k].state, at: runs[k].start };
    }
    if (nextOn !== null && nextNotOn !== null) break;
  }
  return {
    state: current.state,
    since: current.start,
    until: contiguous ? current.end : null,
    next: contiguous && following ? { state: following.state, at: following.start } : null,
    nextOn: current.state === 'on' ? null : nextOn,
    nextNotOn,
    dataEndsAt,
  };
}
