import type { ChargeReading } from '@/ml/types';

import {
  cleanDisplayText,
  initialSheet,
  setTotal,
  sheetAnswer,
  tapLed,
  UNKNOWN_LEVEL,
  unknownAnswer,
} from '../chargeSheetState';

const leds = (lit: number, total: number): ChargeReading => ({
  mode: 'led',
  percent: { value: 65, min: 50, max: 75 },
  segments: { total, lit },
  confidence: 0.8,
});
const display = (value: number): ChargeReading => ({
  mode: 'display',
  percent: { value, min: value, max: value },
  confidence: 0.97,
});

describe('"Вкажіть заряд" sheet (T-018b)', () => {
  test('without a reading nothing is chosen yet and nothing can be saved', () => {
    const s = initialSheet(null, 0.62);
    expect(s.mode).toBeNull();
    expect(s.slider).toBe(0.6);
    expect(sheetAnswer(s)).toBeNull();
  });

  test('a reading from the model chooses and fills its variant, so the user only confirms', () => {
    expect(initialSheet(leds(3, 4))).toMatchObject({ mode: 'leds', total: 4, lit: 3 });
    expect(initialSheet(display(42))).toMatchObject({ mode: 'display', displayText: '42' });
    expect(initialSheet(leds(2, 6))).toMatchObject({ total: 5, lit: 2 }); // more than 5 is shown as 5
  });

  test('3 of 4 LEDs is about 75 %, with the last one blinking it is 50-75 %', () => {
    const s = initialSheet(leds(3, 4));
    expect(sheetAnswer(s)).toEqual({ charge: { level: 0.75, min: 0.75, max: 0.75, isRange: false }, levelSource: 'manual' });
    expect(sheetAnswer({ ...s, blinking: true })).toEqual({
      charge: { level: 0.65, min: 0.5, max: 0.75, isRange: true },
      levelSource: 'manual',
    });
  });

  test('tapping a drawn LED lights it and those before it; tapping the last lit one again turns it off', () => {
    let s = initialSheet(null);
    s = tapLed(s, 2);
    expect(s).toMatchObject({ mode: 'leds', lit: 3 });
    s = tapLed(s, 2);
    expect(s.lit).toBe(2);
    s = tapLed({ ...s, blinking: true }, 0);
    s = tapLed(s, 0);
    expect(s).toMatchObject({ lit: 0, blinking: false });
    expect(sheetAnswer(s)?.charge.level).toBe(0.05);
  });

  test('fewer LEDs in total keep the lit ones within the new total', () => {
    expect(setTotal({ ...initialSheet(leds(4, 5)) }, 3)).toMatchObject({ total: 3, lit: 3 });
  });

  test('the screen value must be a number from 0 to 100', () => {
    const s = { ...initialSheet(null), mode: 'display' as const };
    expect(cleanDisplayText(' 7a5 %')).toBe('75');
    expect(sheetAnswer({ ...s, displayText: '75' })?.charge.level).toBe(0.75);
    expect(sheetAnswer({ ...s, displayText: '42' })?.charge.level).toBe(0.42); // exact, not rounded to 5 %
    expect(sheetAnswer({ ...s, displayText: '100' })?.charge.level).toBe(1);
    expect(sheetAnswer({ ...s, displayText: '' })).toBeNull();
    expect(sheetAnswer({ ...s, displayText: '140' })).toBeNull();
  });

  test('"Не видно" saves the slider; "Не знаю" saves a careful estimate marked as one', () => {
    expect(sheetAnswer({ ...initialSheet(null, 0.3), mode: 'hidden' })?.charge.level).toBe(0.3);
    expect(unknownAnswer()).toEqual({
      charge: { level: UNKNOWN_LEVEL, min: UNKNOWN_LEVEL, max: UNKNOWN_LEVEL, isRange: false },
      levelSource: 'estimate',
    });
  });
});
