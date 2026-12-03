import type { ScheduleDay } from '@/domain/types';

import {
  buildManualDay,
  cycleHourState,
  defaultHourStates,
  hourStatesToSlots,
  mergeScheduleDays,
  slotsToHourStates,
} from '../manualSchedule';

describe('manualSchedule pure helpers (T-069)', () => {
  test('cycleHourState cycles on -> off -> maybe -> on', () => {
    expect(cycleHourState('on')).toBe('off');
    expect(cycleHourState('off')).toBe('maybe');
    expect(cycleHourState('maybe')).toBe('on');
  });

  test('hourStatesToSlots collapses contiguous hours and covers 00:00..24:00', () => {
    const hours = defaultHourStates();
    hours[8] = 'off';
    hours[9] = 'off';
    hours[10] = 'off';
    hours[11] = 'maybe';
    hours[18] = 'off';

    expect(hourStatesToSlots(hours)).toEqual([
      { start: '00:00', end: '08:00', state: 'on' },
      { start: '08:00', end: '11:00', state: 'off' },
      { start: '11:00', end: '12:00', state: 'maybe' },
      { start: '12:00', end: '18:00', state: 'on' },
      { start: '18:00', end: '19:00', state: 'off' },
      { start: '19:00', end: '24:00', state: 'on' },
    ]);
  });

  test('slotsToHourStates round-trips and keeps worst severity for half-hour windows', () => {
    const hours = slotsToHourStates([
      { start: '00:00', end: '03:30', state: 'on' },
      { start: '03:30', end: '07:00', state: 'off' },
      { start: '07:00', end: '08:00', state: 'maybe' },
      { start: '08:00', end: '24:00', state: 'on' },
    ]);
    expect(hours[2]).toBe('on');
    expect(hours[3]).toBe('off'); // 03:30..04:00 has off
    expect(hours[6]).toBe('off');
    expect(hours[7]).toBe('maybe');
    expect(hours[8]).toBe('on');
  });

  test('buildManualDay creates a valid manual ScheduleDay', () => {
    const loc = { region: 'kyiv-oblast', queue: '3.1', provider: null };
    const hours = defaultHourStates();
    hours[0] = 'off';
    hours[1] = 'off';
    const day = buildManualDay(loc, '2026-12-03', hours, '2026-12-03T22:00:00+02:00');
    expect(day.region).toBe('kyiv-oblast');
    expect(day.provider).toBe('manual');
    expect(day.queue).toBe('3.1');
    expect(day.date).toBe('2026-12-03');
    expect(day.status).toBe('schedule');
    expect(day.kind).toBe('forecast');
    expect(day.slots).toEqual([
      { start: '00:00', end: '02:00', state: 'off' },
      { start: '02:00', end: '24:00', state: 'on' },
    ]);
    expect(day.version_hash).toMatch(/^manual:2026-12-03:001{22}$/);
  });

  test('mergeScheduleDays overrides matching dates and sorts ascending', () => {
    const loc = { region: 'kyiv-oblast', queue: '3.1', provider: null };
    const official: ScheduleDay[] = [
      {
        region: 'kyiv-oblast',
        provider: 'manual',
        queue: '3.1',
        date: '2026-12-03',
        status: 'waiting',
        kind: 'official',
        slots: [],
        source_url: '',
        fetched_at: '2026-12-03T10:00:00+02:00',
        version_hash: 'sha256:a',
      },
      {
        region: 'kyiv-oblast',
        provider: 'manual',
        queue: '3.1',
        date: '2026-12-05',
        status: 'schedule',
        kind: 'official',
        slots: [{ start: '00:00', end: '24:00', state: 'on' }],
        source_url: '',
        fetched_at: '2026-12-03T10:00:00+02:00',
        version_hash: 'sha256:b',
      },
    ];
    const manual = [
      buildManualDay(loc, '2026-12-04', defaultHourStates(), '2026-12-03T22:00:00+02:00'),
      buildManualDay(loc, '2026-12-03', defaultHourStates(), '2026-12-03T22:00:00+02:00'),
    ];
    const merged = mergeScheduleDays(official, manual);
    expect(merged.map((d) => d.date)).toEqual(['2026-12-03', '2026-12-04', '2026-12-05']);
    expect(merged[0].version_hash).toMatch(/^manual:/);
    expect(merged[1].version_hash).toMatch(/^manual:/);
    expect(merged[2].kind).toBe('official');
  });
});
