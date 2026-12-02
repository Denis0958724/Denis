import { buildTimeline, getPowerStatus } from '../timeline';
import { fmtHm, wallToMs } from '../time';
import { emergencyDay, makeDay, offDay } from '../testing/builders';

const at = (date: string, hm: string): number => wallToMs(date, hm);

describe('buildTimeline', () => {
  test('returns nothing when the schedule does not cover the start', () => {
    expect(buildTimeline([], at('2026-12-05', '13:00'), at('2026-12-06', '13:00'))).toEqual([]);
  });

  test('merges neighbouring slots with the same state, also across midnight', () => {
    const days = [offDay('2026-12-05', ['18:00', '22:00']), offDay('2026-12-06', ['02:00', '04:00'])];
    const segments = buildTimeline(days, at('2026-12-05', '13:00'), at('2026-12-06', '13:00'));
    expect(segments.map((s) => [fmtHm(s.start), s.on])).toEqual([
      ['13:00', true],
      ['18:00', false],
      ['22:00', true],
      ['02:00', false],
      ['04:00', true],
    ]);
    expect(segments[segments.length - 1].openEnd).toBe(true);
  });

  test('stops at the first gap instead of inventing a schedule', () => {
    const segments = buildTimeline([offDay('2026-12-05', ['18:00', '22:00'])], at('2026-12-05', '13:00'), at('2026-12-06', '13:00'));
    expect(segments[segments.length - 1].end).toBe(at('2026-12-06', '00:00'));
  });

  test('treats maybe as no power but remembers it', () => {
    const day = makeDay('2026-12-05', [['18:00', '22:00', 'maybe']]);
    const segments = buildTimeline([day], at('2026-12-05', '13:00'), at('2026-12-06', '00:00'));
    expect(segments[1]).toMatchObject({ on: false, hasMaybe: true });
  });

  test('ignores days without an applicable schedule', () => {
    expect(buildTimeline([emergencyDay('2026-12-05')], at('2026-12-05', '13:00'), at('2026-12-06', '13:00'))).toEqual([]);
  });

  test('prefers the latest version of the same date', () => {
    const old = offDay('2026-12-05', ['16:00', '20:00']);
    const fresh = { ...offDay('2026-12-05', ['18:00', '22:00']), fetched_at: '2026-12-05T12:00:00+02:00' };
    const segments = buildTimeline([old, fresh], at('2026-12-05', '13:00'), at('2026-12-06', '00:00'));
    expect(fmtHm(segments[1].start)).toBe('18:00');
  });
});

describe('getPowerStatus', () => {
  const days = [offDay('2026-12-05', ['18:00', '22:00']), offDay('2026-12-06', ['06:00', '10:00'])];

  test('light now, next outage at 18:00', () => {
    const status = getPowerStatus(days, at('2026-12-05', '13:00'));
    expect(status.state).toBe('on');
    expect(status.until).toBe(at('2026-12-05', '18:00'));
    expect(status.next).toEqual({ state: 'off', at: at('2026-12-05', '18:00') });
  });

  test('no light now, power returns at 22:00', () => {
    const status = getPowerStatus(days, at('2026-12-05', '19:30'));
    expect(status.state).toBe('off');
    expect(status.since).toBe(at('2026-12-05', '18:00'));
    expect(status.until).toBe(at('2026-12-05', '22:00'));
  });

  test('a run of light continues across midnight', () => {
    const status = getPowerStatus(days, at('2026-12-05', '23:00'));
    expect(status.state).toBe('on');
    expect(status.since).toBe(at('2026-12-05', '22:00'));
    expect(status.until).toBe(at('2026-12-06', '06:00'));
  });

  test('the end is unknown when the schedule ends before the state changes', () => {
    const status = getPowerStatus(days, at('2026-12-06', '12:00'));
    expect(status.state).toBe('on');
    expect(status.until).toBeNull();
    expect(status.dataEndsAt).toBe(at('2026-12-07', '00:00'));
  });

  test('unknown without data', () => {
    expect(getPowerStatus([], at('2026-12-05', '12:00')).state).toBe('unknown');
    expect(getPowerStatus([emergencyDay('2026-12-05')], at('2026-12-05', '12:00')).state).toBe('unknown');
  });

  test('keeps maybe as its own state', () => {
    const status = getPowerStatus([makeDay('2026-12-05', [['18:00', '22:00', 'maybe']])], at('2026-12-05', '19:00'));
    expect(status.state).toBe('maybe');
  });
});
