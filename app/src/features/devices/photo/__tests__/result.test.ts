import type { ChargeReading, DeviceGuess } from '@/ml/types';

import {
  chargeView,
  FALLBACK_OPTIONS,
  formatCharge,
  formParams,
  frameToPhoto,
  guideFrame,
  initialKind,
  isSureCharge,
  kindInSentence,
  LIKELY_MIN_CONFIDENCE,
  photoOutcome,
  serverErrorKey,
} from '../result';
import { ServerInferError } from '@/ml/serverFallbackShared';

describe('serverErrorKey (explicit server recognition, T-018c)', () => {
  test('no connection says so; anything else means the server cannot recognize now', () => {
    expect(serverErrorKey(new ServerInferError(0, 'network_error', 'x'))).toBe('device.photo.serverOffline');
    expect(serverErrorKey(new ServerInferError(503, 'infer_not_configured', 'x'))).toBe('device.photo.serverUnavailable');
    expect(serverErrorKey(new Error('boom'))).toBe('device.photo.serverUnavailable');
  });
});

describe('isSureCharge (auto-save without asking, thresholds from docs/models/charge_reader.md)', () => {
  const led = (confidence: number): ChargeReading => ({
    mode: 'led',
    percent: { value: 65, min: 50, max: 75 },
    segments: { total: 4, lit: 3 },
    confidence,
  });
  const digits = (confidence: number, value = 81): ChargeReading => ({
    mode: 'display',
    percent: { value, min: value, max: value },
    confidence,
  });

  test('lights are saved from 0.90, digits from 0.95; below that the sheet opens filled in', () => {
    expect(isSureCharge(led(0.9))).toBe(true);
    expect(isSureCharge(led(0.89))).toBe(false);
    expect(isSureCharge(digits(0.95))).toBe(true);
    expect(isSureCharge(digits(0.94))).toBe(false);
    expect(isSureCharge(null)).toBe(false);
  });

  test('"no light is on" is never saved without asking: the model says it about dark or empty photos too', () => {
    expect(isSureCharge({ ...led(0.96), segments: { total: 4, lit: 0 } })).toBe(false);
    expect(isSureCharge({ ...led(0.96), segments: { total: 4, lit: 1 } })).toBe(true);
  });

  test('a single digit on a screen (below 10 %) is never saved without asking', () => {
    expect(isSureCharge(digits(0.99, 9))).toBe(false);
    expect(isSureCharge(digits(0.99, 10))).toBe(true);
    expect(isSureCharge({ ...digits(0.99, 7), mode: 'screenshot' })).toBe(false);
  });
});

const guess = (accepted: boolean, ...kinds: DeviceGuess['kind'][]): DeviceGuess => ({
  kind: kinds[0],
  confidence: accepted ? 0.92 : 0.41,
  top3: kinds.map((kind, i) => ({ kind, confidence: [0.92, 0.05, 0.02][i] ?? 0.01 })),
  accepted,
});

const display = (value: number): ChargeReading => ({ mode: 'display', percent: { value, min: value, max: value }, confidence: 0.97 });
const leds = (lit: number, total: number, value: number, min: number, max: number): ChargeReading => ({
  mode: 'led',
  percent: { value, min, max },
  segments: { total, lit },
  confidence: 0.8,
});

describe('photoOutcome', () => {
  test('a confident type with a display reading is "recognized" with two alternatives for a one-tap fix', () => {
    const o = photoOutcome(guess(true, 'powerbank', 'power_station', 'ups'), display(75));
    expect(o).toEqual({
      status: 'recognized',
      kind: 'powerbank',
      alternatives: ['power_station', 'ups'],
      charge: { level: 0.75, min: 0.75, max: 0.75, isRange: false },
    });
  });

  test('a confident type without a charge reading is still recognized, charge is left to the form', () => {
    const o = photoOutcome(guess(true, 'router', 'ups', 'other'), null);
    expect(o).toMatchObject({ status: 'recognized', kind: 'router', charge: null });
  });

  test('an unsure type offers exactly the three best types', () => {
    const o = photoOutcome(guess(false, 'power_station', 'ups', 'battery_12v'), leds(3, 4, 65, 50, 75));
    expect(o).toMatchObject({ status: 'unsure', options: ['power_station', 'ups', 'battery_12v'] });
  });

  test('an unsure type with fewer than three classes is filled up from the common ones without repeats', () => {
    const o = photoOutcome(guess(false, 'powerbank'), null);
    expect(o).toEqual({ status: 'unsure', options: ['powerbank', 'power_station', 'ups'], likely: 'powerbank', charge: null });
  });

  test('no type but a charge: the user picks the type from the common ones', () => {
    const o = photoOutcome(null, display(40));
    expect(o).toMatchObject({ status: 'unsure', options: [...FALLBACK_OPTIONS], likely: null });
  });
});

describe('"Схоже на" below the model threshold (T-139)', () => {
  const below = (confidence: number): DeviceGuess => ({
    kind: 'powerbank',
    confidence,
    accepted: false,
    top3: [
      { kind: 'powerbank', confidence },
      { kind: 'other', confidence: 0.2 },
      { kind: 'smartphone', confidence: 0.1 },
    ],
  });

  test("Denis's photos (0.31-0.40 in the app) name the first guess and choose it already", () => {
    for (const c of [0.31, 0.36, 0.4]) {
      const o = photoOutcome(below(c), null);
      expect(o).toMatchObject({ status: 'unsure', likely: 'powerbank', options: ['powerbank', 'other', 'smartphone'] });
      expect(initialKind(o)).toBe('powerbank');
    }
  });

  test('the floor is inclusive; below it the first guess is not named and nothing is chosen', () => {
    expect(photoOutcome(below(LIKELY_MIN_CONFIDENCE), null)).toMatchObject({ likely: 'powerbank' });
    const low = photoOutcome(below(0.29), null);
    expect(low).toMatchObject({ status: 'unsure', likely: null });
    expect(initialKind(low)).toBeNull();
  });

  test('a confident type is still "recognized" and chosen; a charge-only or failed result chooses nothing', () => {
    expect(initialKind(photoOutcome(guess(true, 'router', 'ups', 'other'), null))).toBe('router');
    expect(initialKind(photoOutcome(null, display(30), true))).toBeNull();
    expect(initialKind(photoOutcome(null, null))).toBeNull();
  });

  test('nothing recognized means manual input', () => {
    expect(photoOutcome(null, null)).toEqual({ status: 'failed' });
  });

  test('updating an existing device needs only the charge', () => {
    expect(photoOutcome(null, display(30), true)).toEqual({ status: 'charge', charge: { level: 0.3, min: 0.3, max: 0.3, isRange: false } });
    expect(photoOutcome(guess(true, 'laptop'), null, true)).toEqual({ status: 'failed' });
  });
});

describe('chargeView', () => {
  test('counted LEDs are "3 of 4 is about 75 %", not a range (Denis, 02_ДИЗАЙН.md 6.3)', () => {
    expect(chargeView(leds(3, 4, 65, 50, 75))).toEqual({
      level: 0.75,
      min: 0.75,
      max: 0.75,
      isRange: false,
      leds: { lit: 3, total: 4 },
    });
  });

  test('an LED reading without counted segments keeps the range the reader gave', () => {
    const r = { ...leds(3, 4, 65, 50, 75), segments: undefined };
    expect(chargeView(r)).toEqual({ level: 0.65, min: 0.5, max: 0.75, isRange: true });
  });

  test('values outside 0..100 are clamped', () => {
    expect(chargeView(display(104))).toEqual({ level: 1, min: 1, max: 1, isRange: false });
  });

  test('null stays null', () => {
    expect(chargeView(null)).toBeNull();
  });
});

describe('formatCharge', () => {
  test('Ukrainian uses a no-break space before %, English none', () => {
    const c = chargeView(display(75))!;
    expect(formatCharge(c, 'uk')).toBe('75 %');
    expect(formatCharge(c, 'en')).toBe('75%');
  });

  test('a range uses an en dash', () => {
    const c = { level: 0.65, min: 0.5, max: 0.75, isRange: true };
    expect(formatCharge(c, 'uk')).toBe('50–75 %');
    expect(formatCharge(c, 'en')).toBe('50–75%');
  });
});

describe('kindInSentence', () => {
  test.each([
    ['Павербанк', 'uk', 'павербанк'],
    ['Зарядна станція', 'uk', 'зарядна станція'],
    ['ДБЖ', 'uk', 'ДБЖ'],
    ['Акумулятор 12 В', 'uk', 'акумулятор 12 В'],
    ['Power bank', 'en', 'power bank'],
    ['UPS', 'en', 'UPS'],
    ['12 V battery', 'en', '12 V battery'],
  ] as const)('%s -> %s', (name, lang, expected) => {
    expect(kindInSentence(name, lang)).toBe(expected);
  });
});

describe('formParams', () => {
  test('a new device passes the type and the level', () => {
    expect(formParams('powerbank', chargeView(display(75)))).toEqual({ source: 'photo', kind: 'powerbank', level: '0.75' });
  });

  test('an existing device passes its id instead of the type', () => {
    expect(formParams('powerbank', chargeView(display(30)), 'd1')).toEqual({ source: 'photo', id: 'd1', level: '0.3' });
  });

  test('without a reading the level is left to the form', () => {
    expect(formParams('router', null)).toEqual({ source: 'photo', kind: 'router' });
  });
});

describe('guide frame and photo pixels', () => {
  test('the frame is centered and wide', () => {
    const f = guideFrame({ width: 360, height: 480 });
    expect(Math.abs(f.x + f.w / 2 - 180)).toBeLessThanOrEqual(1);
    expect(Math.abs(f.y + f.h / 2 - 240)).toBeLessThanOrEqual(1);
    expect(f.w).toBeGreaterThan(f.h);
  });

  test('a portrait photo shown in a portrait view of another ratio maps with the cut-off edges', () => {
    // View 360x480 (3:4), photo 3000x4000 (3:4): plain scaling by 8.333.
    const r = frameToPhoto({ width: 360, height: 480 }, { x: 50, y: 180, w: 260, h: 120 }, { width: 3000, height: 4000 });
    expect(r).toEqual({ x: 417, y: 1500, w: 2167, h: 1000 });
  });

  test('a 9:16 photo in a 3:4 view: top and bottom of the photo are cut off', () => {
    const r = frameToPhoto({ width: 300, height: 400 }, { x: 0, y: 0, w: 300, h: 400 }, { width: 1080, height: 1920 });
    // The whole view corresponds to the middle 1440 px of the 1920 px height.
    expect(r).toEqual({ x: 0, y: 240, w: 1080, h: 1440 });
  });

  test('the result never leaves the photo', () => {
    const r = frameToPhoto({ width: 100, height: 100 }, { x: -10, y: -10, w: 200, h: 200 }, { width: 50, height: 50 });
    expect(r.x).toBeGreaterThanOrEqual(0);
    expect(r.y).toBeGreaterThanOrEqual(0);
    expect(r.x + r.w).toBeLessThanOrEqual(50);
    expect(r.y + r.h).toBeLessThanOrEqual(50);
  });
});

