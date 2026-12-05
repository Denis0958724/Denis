import type { ScheduleDay } from '@/domain/types';

import {
  diffChangedOutageSpans,
  formatShortDate,
  formatSpanRange,
  pickDayForSegment,
  pickPreviousSlotsFromHistory,
  summarizeSpans,
  type HistoryVersion,
  waitingTitle,
} from '../helpers';

const BASE_DAY: ScheduleDay = {
  region: 'kyiv-city',
  provider: 'dtek-kyiv',
  queue: '19.1',
  date: '2026-12-03',
  status: 'schedule',
  slots: [
    { start: '00:00', end: '04:00', state: 'on' },
    { start: '04:00', end: '08:00', state: 'off' },
    { start: '08:00', end: '16:00', state: 'on' },
    { start: '16:00', end: '20:00', state: 'maybe' },
    { start: '20:00', end: '24:00', state: 'on' },
  ],
  source_url: 'https://example.com',
  fetched_at: '2026-12-03T12:00:00+02:00',
  version_hash: 'sha256:new',
  kind: 'official',
};

describe('schedule screen helpers', () => {
  it('summarizes on, off, and maybe durations in minutes', () => {
    const summary = summarizeSpans([
      { start: 0, end: 240, state: 'on' },
      { start: 240, end: 480, state: 'off' },
      { start: 480, end: 960, state: 'on' },
      { start: 960, end: 1200, state: 'maybe' },
      { start: 1200, end: 1440, state: 'on' },
    ]);
    expect(summary).toEqual({ onMin: 960, offMin: 240, maybeMin: 240 });
  });

  it('extracts changed previous outage intervals without touching unchanged ones', () => {
    const previous = [
      { start: '00:00', end: '04:00', state: 'on' as const },
      { start: '04:00', end: '08:00', state: 'off' as const },
      { start: '08:00', end: '18:00', state: 'on' as const },
      { start: '18:00', end: '22:00', state: 'off' as const },
      { start: '22:00', end: '24:00', state: 'on' as const },
    ];
    const diff = diffChangedOutageSpans(BASE_DAY.slots, previous);
    expect(diff.map(formatSpanRange)).toEqual(['18:00 – 22:00']);
  });

  it('falls back to penultimate history version when day.previous_slots is absent', () => {
    const versions: HistoryVersion[] = [
      {
        version_hash: 'sha256:old',
        fetched_at: '2026-12-03T08:00:00+02:00',
        last_seen_at: '2026-12-03T10:00:00+02:00',
        status: 'schedule',
        slots: [{ start: '18:00', end: '22:00', state: 'off' }],
        is_current: false,
      },
      {
        version_hash: 'sha256:new',
        fetched_at: '2026-12-03T12:00:00+02:00',
        last_seen_at: '2026-12-03T12:00:00+02:00',
        status: 'schedule',
        slots: BASE_DAY.slots,
        is_current: true,
      },
    ];
    expect(pickPreviousSlotsFromHistory(BASE_DAY, versions)).toEqual([
      { start: '18:00', end: '22:00', state: 'off' },
    ]);
  });

  it('picks today and tomorrow days in Europe/Kyiv', () => {
    const nowMs = Date.parse('2026-12-03T14:00:00+02:00');
    const tomorrowDay: ScheduleDay = { ...BASE_DAY, date: '2026-12-04' };
    const todayPick = pickDayForSegment([BASE_DAY, tomorrowDay], 'today', nowMs);
    const tomorrowPick = pickDayForSegment([BASE_DAY, tomorrowDay], 'tomorrow', nowMs);
    expect(todayPick.targetDate).toBe('2026-12-03');
    expect(todayPick.day?.date).toBe('2026-12-03');
    expect(tomorrowPick.targetDate).toBe('2026-12-04');
    expect(tomorrowPick.day?.date).toBe('2026-12-04');
  });

  it('formats short dates for uk and en', () => {
    expect(formatShortDate('2026-12-03', 'uk')).toBe('3 груд.');
    expect(formatShortDate('2026-12-03', 'en')).toBe('Dec 3');
  });
});

// BUG-028: the Tomorrow tab said "today's schedule is not published" when tomorrow was still waiting.
describe('waitingTitle', () => {
  const NOW = Date.UTC(2026, 11, 5, 9, 0); // 11:00 in Kyiv on 5 December 2026

  it('names today, tomorrow or the date of the day that is still waiting', () => {
    expect(waitingTitle('2026-12-05', NOW, 'uk')).toEqual({ key: 'schedule.waitingToday' });
    expect(waitingTitle('2026-12-06', NOW, 'uk')).toEqual({ key: 'schedule.waitingTomorrow' });
    expect(waitingTitle('2026-12-08', NOW, 'uk')).toEqual({ key: 'schedule.waitingDate', params: { date: '8 груд.' } });
    expect(waitingTitle('2026-12-08', NOW, 'en')).toEqual({ key: 'schedule.waitingDate', params: { date: 'Dec 8' } });
  });

  it('follows the Kyiv day, not UTC, around midnight', () => {
    const late = Date.UTC(2026, 11, 5, 22, 30); // 00:30 on 6 December in Kyiv
    expect(waitingTitle('2026-12-06', late, 'uk')).toEqual({ key: 'schedule.waitingToday' });
    expect(waitingTitle('2026-12-07', late, 'uk')).toEqual({ key: 'schedule.waitingTomorrow' });
  });
});
