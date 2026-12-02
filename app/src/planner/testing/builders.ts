import type { Device, PlannerInput, ScheduleDay, ScheduleSlot, SlotState } from '../../domain/types';

export type Window = [start: string, end: string, state: SlotState];

/** Builds a day whose slots cover 00:00-24:00: "on" everywhere except the given windows. */
export function makeDay(date: string, windows: Window[], extra: Partial<ScheduleDay> = {}): ScheduleDay {
  const sorted = [...windows].sort((a, b) => (a[0] < b[0] ? -1 : 1));
  const slots: ScheduleSlot[] = [];
  let cursor = '00:00';
  for (const [start, end, state] of sorted) {
    if (start > cursor) slots.push({ start: cursor, end: start, state: 'on' });
    slots.push({ start, end, state });
    cursor = end;
  }
  if (cursor < '24:00') slots.push({ start: cursor, end: '24:00', state: 'on' });
  return {
    region: 'kyiv-city',
    provider: 'dtek-kyiv',
    queue: '3.1',
    date,
    status: 'schedule',
    slots,
    source_url: 'https://example.test/schedule',
    fetched_at: `${date}T08:00:00+02:00`,
    version_hash: `sha256:test-${date}`,
    kind: 'official',
    ...extra,
  };
}

export function offDay(date: string, ...ranges: [string, string][]): ScheduleDay {
  return makeDay(date, ranges.map(([s, e]) => [s, e, 'off'] as Window));
}

export function emergencyDay(date: string): ScheduleDay {
  return makeDay(date, [], { status: 'emergency', slots: [] });
}

export function waitingDay(date: string): ScheduleDay {
  return makeDay(date, [], { status: 'waiting', slots: [] });
}

export function device(partial: Partial<Device> & Pick<Device, 'id'>, levelAt = '2026-12-05T12:55:00+02:00'): Device {
  return {
    kind: 'other',
    name: partial.id,
    capacityWh: null,
    level: 1,
    levelAt,
    levelSource: 'manual',
    chargeInputW: 0,
    priority: 4,
    ...partial,
  };
}

export function input(partial: Partial<PlannerInput> & Pick<PlannerInput, 'devices'>): PlannerInput {
  return {
    now: '2026-12-05T13:00:00+02:00',
    horizonHours: 24,
    days: [],
    powerNow: 'on',
    risk: 'low',
    prefs: { leadMinutes: 30 },
    ...partial,
  };
}
