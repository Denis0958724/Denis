import { layout } from '@/theme/tokens';

import { COMPACT_HEIGHT, HIT_BAND, hitBandStyle } from '../touchArea';

describe('compact control touch area (T-078)', () => {
  it('reaches the minimum touch target with the band above and below', () => {
    expect(COMPACT_HEIGHT + 2 * HIT_BAND).toBeGreaterThanOrEqual(layout.minTouchTarget);
  });

  it('keeps the visible control smaller than the touch target, as designed', () => {
    expect(COMPACT_HEIGHT).toBeLessThan(layout.minTouchTarget);
    expect(HIT_BAND).toBeGreaterThan(0);
  });

  it('does not change the layout: the negative margin cancels the band', () => {
    expect(hitBandStyle.paddingVertical + hitBandStyle.marginVertical).toBe(0);
  });
});
