import { PRESSED_SCALE, pressScaleTarget } from '../pressScalePlan';

describe('pressScalePlan', () => {
  it('uses a restrained two-percent scale while pressed', () => {
    expect(pressScaleTarget(true, false)).toBe(PRESSED_SCALE);
    expect(PRESSED_SCALE).toBe(0.98);
  });

  it('returns to the resting size after release', () => {
    expect(pressScaleTarget(false, false)).toBe(1);
  });

  it('does not move the control when reduced motion is enabled', () => {
    expect(pressScaleTarget(true, true)).toBe(1);
    expect(pressScaleTarget(false, true)).toBe(1);
  });
});
