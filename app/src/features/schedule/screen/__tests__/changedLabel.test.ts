import { changedLabel } from '../changedLabel';

const now = Date.parse('2026-12-03T02:46:00+02:00');

describe('schedule change label (BUG-013)', () => {
  test('a change today keeps the short form', () => {
    expect(changedLabel('2026-12-03T01:10:00+02:00', now, 'uk')).toEqual({ key: 'schedule.changedAt', params: { time: '01:10' } });
  });

  test('a change late yesterday says yesterday', () => {
    expect(changedLabel('2026-12-02T23:42:00+02:00', now, 'uk')).toEqual({ key: 'schedule.changedAtYesterday', params: { time: '23:42' } });
  });

  test('an older change names the date', () => {
    const label = changedLabel('2026-11-30T09:05:00+02:00', now, 'uk');
    expect(label.key).toBe('schedule.changedAtDate');
    expect(label.params.time).toBe('09:05');
    expect(label.params.date.length).toBeGreaterThan(0);
  });

  test('days are counted in Kyiv time, not UTC', () => {
    // 23:30 UTC on 2 Dec is 01:30 on 3 Dec in Kyiv: that is today.
    expect(changedLabel('2026-12-02T23:30:00Z', now, 'uk').key).toBe('schedule.changedAt');
  });
});
