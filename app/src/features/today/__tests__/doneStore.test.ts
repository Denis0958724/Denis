import type { PlanAction } from '@/domain/types';

import { isDone, type DoneMark } from '../doneStore';

const H = 3_600_000;
const t0 = Date.parse('2026-12-05T10:00:00+02:00');

function action(at: number, durationMin = 40): PlanAction {
  return {
    id: `charge:st1:${new Date(at).toISOString()}`,
    at: new Date(at).toISOString(),
    kind: 'charge',
    deviceId: 'st1',
    durationMin,
    reasonKey: 'plan.reason.baseline',
    reasonParams: {},
  };
}

describe('isDone', () => {
  it('matches the same future action and not a later one for the same device', () => {
    const marks: Record<string, DoneMark[]> = { 'charge:st1': [{ at: t0 + 2 * H, markedAt: t0 }] };
    expect(isDone(marks, action(t0 + 2 * H), t0 + 10 * 60_000)).toBe(true);
    expect(isDone(marks, action(t0 + 6 * H), t0 + 10 * 60_000)).toBe(false);
  });

  it('keeps a "now" action ticked while its start moves with the clock', () => {
    const marks: Record<string, DoneMark[]> = { 'charge:st1': [{ at: t0, markedAt: t0 }] };
    expect(isDone(marks, action(t0 + 20 * 60_000), t0 + 20 * 60_000)).toBe(true);
    expect(isDone(marks, action(t0 + 2 * H), t0 + 2 * H)).toBe(false);
  });

  it('is false without marks', () => {
    expect(isDone({}, action(t0), t0)).toBe(false);
  });
});
