import type { ChargeReading } from '@/ml/types';

import { pickBestChargeFrame, SERIES_MAX, SERIES_MIN, seriesStep } from '../seriesState';

describe('seriesStep (T-147)', () => {
  test('0 frames: initial state', () => {
    expect(seriesStep(0)).toEqual({
      count: 0,
      target: SERIES_MIN,
      max: SERIES_MAX,
      canFinishEarly: false,
      ready: false,
      full: false,
      nextNumber: 1,
    });
  });

  test('1-2 frames: can finish early, not yet at target', () => {
    expect(seriesStep(1)).toMatchObject({ count: 1, canFinishEarly: true, ready: false, full: false, nextNumber: 2 });
    expect(seriesStep(2)).toMatchObject({ count: 2, canFinishEarly: true, ready: false, full: false, nextNumber: 3 });
  });

  test('3-4 frames: ready for "Готово", not full yet', () => {
    expect(seriesStep(3)).toMatchObject({ count: 3, canFinishEarly: false, ready: true, full: false, nextNumber: 4 });
    expect(seriesStep(4)).toMatchObject({ count: 4, canFinishEarly: false, ready: true, full: false, nextNumber: 5 });
  });

  test('5 frames: full', () => {
    expect(seriesStep(5)).toMatchObject({ count: 5, canFinishEarly: false, ready: true, full: true, nextNumber: 5 });
  });
});

describe('pickBestChargeFrame (T-147)', () => {
  const frames = [{ uri: 'a' }, { uri: 'b' }, { uri: 'c' }];

  test('returns first sure reading when present', () => {
    const low: ChargeReading = { mode: 'display', percent: { value: 60, min: 60, max: 60 }, confidence: 0.8 };
    const sure: ChargeReading = { mode: 'display', percent: { value: 84, min: 84, max: 84 }, confidence: 0.97 };
    expect(pickBestChargeFrame(frames, [low, sure, null])).toEqual({ frame: frames[1], reading: sure });
  });

  test('returns highest-confidence reading when none is sure', () => {
    const r1: ChargeReading = { mode: 'led', percent: { value: 50, min: 25, max: 50 }, segments: { lit: 2, total: 4 }, confidence: 0.65 };
    const r2: ChargeReading = { mode: 'led', percent: { value: 75, min: 50, max: 75 }, segments: { lit: 3, total: 4 }, confidence: 0.82 };
    expect(pickBestChargeFrame(frames, [r1, null, r2])).toEqual({ frame: frames[2], reading: r2 });
  });

  test('falls back to first frame with null when no reading succeeded', () => {
    expect(pickBestChargeFrame(frames, [null, null, null])).toEqual({ frame: frames[0], reading: null });
  });
});
