import { withPersonalEstimates } from '@/planner';
import { device, makeDay } from '@/planner/testing/builders';

import { personalText } from '../DeviceCard';
import { MAX_SAMPLES_PER_DEVICE, sampleFromLevelChange, withSample } from '../readings';

// The stores persist to SQLite on a phone; in tests they keep everything in memory (jest hoists this mock).
jest.mock('@/storage/kv', () => {
  const mem = new Map<string, string>();
  return {
    kv: {
      getItem: async (k: string) => mem.get(k) ?? null,
      setItem: async (k: string, v: string) => {
        mem.set(k, v);
      },
      removeItem: async (k: string) => {
        mem.delete(k);
      },
    },
  };
});

// Outage 14:00-18:00 on 5 December; the power bank feeds a 9 W router through it.
const days = [makeDay('2026-12-05', [['14:00', '18:00', 'off']])];
const pb = device(
  { id: 'pb', name: 'PB', kind: 'powerbank', capacityWh: 74, level: 0.8, levelSource: 'manual', chargeInputW: 22, priority: 1 },
  '2026-12-05T14:30:00+02:00',
);
const router = device({ id: 'router', name: 'Router', kind: 'router', capacityWh: null, drawW: 9, priority: 1, poweredBy: 'pb' });
const at = (hm: string) => `2026-12-05T${hm}:00+02:00`;
const later = (level: number, hm: string, extra: Partial<typeof pb> = {}) => ({ ...pb, level, levelAt: at(hm), ...extra });

describe('level readings for personal estimates (T-019)', () => {
  test('two readings inside one planned outage give a discharge sample with the loads behind the device', () => {
    const next = later(0.45, '17:30', { levelSource: 'photo' });
    const sample = sampleFromLevelChange(pb, next, [next, router], days);
    expect(sample).toMatchObject({
      deviceId: 'pb',
      kind: 'discharge',
      fromAt: at('14:30'),
      toAt: at('17:30'),
      fromLevel: 0.8,
      toLevel: 0.45,
      loadW: 9,
      levelError: 0.04, // the manual reading is the rougher one
    });
  });

  test('nothing is recorded when the light could have been on in between, the level went up, or the device changed', () => {
    expect(sampleFromLevelChange(pb, later(0.45, '18:30'), [router], days)).toBeNull();
    expect(sampleFromLevelChange(pb, later(0.9, '17:30'), [router], days)).toBeNull();
    expect(sampleFromLevelChange(pb, later(0.45, '17:30', { capacityWh: 100 }), [router], days)).toBeNull();
    expect(sampleFromLevelChange(pb, later(0.45, '17:30', { kind: 'power_station' }), [router], days)).toBeNull();
    expect(sampleFromLevelChange(pb, { ...pb, level: 0.5 }, [router], days)).toBeNull();
  });

  test('a device without loads gives no sample: the drop cannot be explained', () => {
    const next = later(0.45, '17:30');
    expect(sampleFromLevelChange(pb, next, [next], days)).toBeNull();
  });

  test('the store keeps the newest readings per device and leaves other devices alone', () => {
    const base = sampleFromLevelChange(pb, later(0.45, '17:30'), [router], days)!;
    let samples = [{ ...base, deviceId: 'other' }];
    for (let i = 0; i < MAX_SAMPLES_PER_DEVICE + 5; i++) {
      const toAt = new Date(Date.parse(base.toAt) + i * 60_000).toISOString();
      samples = withSample(samples, { ...base, toAt });
    }
    const mine = samples.filter((s) => s.deviceId === 'pb');
    expect(mine).toHaveLength(MAX_SAMPLES_PER_DEVICE);
    expect(mine[0].toAt).toBe(new Date(Date.parse(base.toAt) + 5 * 60_000).toISOString());
    expect(samples.filter((s) => s.deviceId === 'other')).toHaveLength(1);
  });

  test('a recorded reading reaches the planner as a personal estimate', () => {
    // 3 hours from 80 to 45 % with 9 W: the catalog predicts about 2.6 hours, so the bank lasts longer.
    const next = later(0.45, '17:30');
    const sample = sampleFromLevelChange(pb, next, [next, router], days)!;
    const [withEstimate] = withPersonalEstimates([next], [sample], at('17:31'));
    expect(withEstimate.personal?.n).toBe(1);
    expect(withEstimate.personal?.capacityScale).toBeGreaterThan(1);
  });

  test('the card says the forecast is refined, with its accuracy when it shows how long the device lasts', () => {
    const t = (k: string, p?: Record<string, string | number>) => (p ? `${k} ${JSON.stringify(p)}` : k);
    const personal = { capacityScale: 1.1, chargeRateScale: 1, sigma: 0.1, n: 3 };
    const forecast = { deviceId: 'pb', idle: false, runsUntil: null, autonomyH: 6 } as never;
    expect(personalText(t, { ...pb, personal }, forecast, 'uk')).toBe('device.personalRefinedSpread {"spread":"36 хв"}');
    expect(personalText(t, { ...pb, personal }, null, 'en')).toBe('device.personalRefined');
    expect(personalText(t, pb, forecast, 'uk')).toBeNull();
    expect(personalText(t, { ...pb, personal: { ...personal, n: 0 } }, forecast, 'uk')).toBeNull();
  });
});
