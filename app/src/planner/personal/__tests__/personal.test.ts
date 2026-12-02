import { buildPlan } from '../../buildPlan';
import { device, input, offDay } from '../../testing/builders';
import { estimatePersonal, forecastSpreadHours, rejectReason, withPersonalEstimates } from '../estimate';
import type { EnergySample } from '../estimate';
import { chargeSampleFromReadings, dischargeSampleFromReadings, insidePlannedOutage, subtreeDrawW } from '../samples';

const NOW = '2026-12-05T13:00:00+02:00';
const station = device({ id: 'station', name: 'Station', kind: 'power_station', capacityWh: 100, level: 1, chargeInputW: 100, priority: 2 });

/** A discharge sample for a station with a 10 W load whose real runtime is `scale` times the catalog one. */
function discharge(scale: number, opts: Partial<EnergySample> & { day?: number; drop?: number; hours?: number } = {}): EnergySample {
  const drop = opts.drop ?? 0.4;
  const predictedHours = (drop * 100) / (10 / 0.85);
  const hours = opts.hours ?? predictedHours * scale;
  const to = Date.parse(NOW) - (opts.day ?? 0) * 86_400_000;
  const from = to - hours * 3_600_000;
  return {
    deviceId: 'station',
    kind: 'discharge',
    fromAt: new Date(from).toISOString(),
    toAt: new Date(to).toISOString(),
    fromLevel: 0.9,
    toLevel: 0.9 - drop,
    loadW: 10,
    levelError: 0.03,
    ...opts,
  };
}

describe('estimatePersonal', () => {
  test('without samples the catalog is trusted and the uncertainty is the prior', () => {
    expect(estimatePersonal(station, [], NOW)).toEqual({ capacityScale: 1, chargeRateScale: 1, sigma: 0.25, n: 0 });
  });

  test('one clean sample moves the estimate toward the truth, but not all the way', () => {
    const result = estimatePersonal(station, [discharge(0.7)], NOW);
    expect(result.capacityScale).toBeLessThan(0.95);
    expect(result.capacityScale).toBeGreaterThan(0.7);
    expect(result.n).toBe(1);
  });

  test('many samples converge on the truth and the uncertainty shrinks', () => {
    const sigmas: number[] = [];
    let last = 1;
    for (const k of [1, 2, 4, 8]) {
      const samples = Array.from({ length: k }, (_, i) => discharge(0.7, { day: i }));
      const result = estimatePersonal(station, samples, NOW);
      sigmas.push(result.sigma);
      last = result.capacityScale;
    }
    expect(last).toBeGreaterThan(0.67);
    expect(last).toBeLessThan(0.73);
    expect([...sigmas].sort((a, b) => b - a)).toEqual(sigmas);
    expect(sigmas[3]).toBeLessThan(0.1);
  });

  test('a big drop counts more than a small one', () => {
    const small = estimatePersonal(station, [discharge(0.6, { drop: 0.12, fromLevel: 0.5, toLevel: 0.38 })], NOW);
    const big = estimatePersonal(station, [discharge(0.6, { drop: 0.5, fromLevel: 0.9, toLevel: 0.4 })], NOW);
    expect(big.capacityScale).toBeLessThan(small.capacityScale);
    expect(big.sigma).toBeLessThan(small.sigma);
  });

  test('one wrong reading does not drag the estimate', () => {
    const good = Array.from({ length: 6 }, (_, i) => discharge(0.7, { day: i + 1 }));
    const clean = estimatePersonal(station, good, NOW).capacityScale;
    const withOutlier = estimatePersonal(station, [...good, discharge(3, { day: 0 })], NOW).capacityScale;
    expect(Math.abs(withOutlier - clean)).toBeLessThan(0.06);
  });

  test('recent samples count more than old ones (batteries age)', () => {
    const oldSamples = Array.from({ length: 4 }, (_, i) => discharge(1, { day: 300 + i }));
    const newSamples = Array.from({ length: 4 }, (_, i) => discharge(0.6, { day: i }));
    const result = estimatePersonal(station, [...oldSamples, ...newSamples], NOW);
    expect(result.capacityScale).toBeLessThan(0.7);
  });

  test('the order of samples does not matter', () => {
    const samples = [discharge(0.7, { day: 0 }), discharge(0.8, { day: 1 }), discharge(0.65, { day: 2 }), discharge(0.75, { day: 3 })];
    expect(estimatePersonal(station, [...samples].reverse(), NOW)).toEqual(estimatePersonal(station, samples, NOW));
  });

  test('charge samples give the charging speed', () => {
    // 100 Wh at 100 W in: 88 Wh/h ideal, 88 % per hour. Real charging reaches 60 % of that.
    const hours = 0.5;
    const gain = 0.88 * 0.6 * hours;
    const to = Date.parse(NOW);
    const sample: EnergySample = {
      deviceId: 'station',
      kind: 'charge',
      fromAt: new Date(to - hours * 3_600_000).toISOString(),
      toAt: new Date(to).toISOString(),
      fromLevel: 0.2,
      toLevel: 0.2 + gain,
      levelError: 0.02,
    };
    const many = Array.from({ length: 6 }, (_, i) => ({ ...sample, toAt: new Date(to - i * 86_400_000).toISOString(), fromAt: new Date(to - i * 86_400_000 - hours * 3_600_000).toISOString() }));
    const result = estimatePersonal(station, many, NOW);
    expect(result.chargeRateScale).toBeGreaterThan(0.55);
    expect(result.chargeRateScale).toBeLessThan(0.65);
  });

  test('charging into the slow top range counts less', () => {
    const to = Date.parse(NOW);
    const make = (fromLevel: number, toLevel: number): EnergySample => ({
      deviceId: 'station',
      kind: 'charge',
      fromAt: new Date(to - 3_600_000).toISOString(),
      toAt: new Date(to).toISOString(),
      fromLevel,
      toLevel,
      levelError: 0.02,
    });
    const normal = estimatePersonal(station, [make(0.2, 0.6)], NOW).chargeRateScale;
    const tapered = estimatePersonal(station, [make(0.5, 0.97)], NOW).chargeRateScale;
    expect(Math.abs(tapered - 1)).toBeLessThan(Math.abs(normal - 1) + 0.2);
  });
});

describe('which samples are used', () => {
  test.each([
    ['another device', { deviceId: 'other' }, 'wrong_device'],
    ['too short', { hours: 0.1 }, 'too_short'],
    ['a tiny drop', { fromLevel: 0.5, toLevel: 0.45 }, 'small_change'],
    ['no known load', { loadW: 0 }, 'no_load'],
    ['a level above 100 %', { fromLevel: 1.4 }, 'bad_level'],
  ])('%s is ignored', (_name, patch, reason) => {
    const sample = discharge(0.7, patch as Partial<EnergySample> & { hours?: number });
    expect(rejectReason(station, sample)).toBe(reason);
    expect(estimatePersonal(station, [sample], NOW).n).toBe(0);
  });

  test('a device without a battery has nothing to estimate', () => {
    const router = device({ id: 'station', kind: 'router', drawW: 10 });
    expect(rejectReason(router, discharge(0.7))).toBe('no_battery');
  });

  test('time that runs backwards is rejected', () => {
    const sample = { ...discharge(0.7), toAt: '2026-12-01T00:00:00+02:00' };
    expect(rejectReason(station, sample)).toBe('bad_time');
  });
});

describe('use in the plan', () => {
  const router = device({ id: 'router', name: 'Router', kind: 'router', drawW: 12, priority: 1, poweredBy: 'station' });
  const days = [offDay('2026-12-05', ['18:00', '22:00'])];

  test('withPersonalEstimates leaves devices without samples untouched', () => {
    const [a, b] = withPersonalEstimates([station, router], [discharge(0.7)], NOW);
    expect(a.personal?.n).toBe(1);
    expect(b).toBe(router);
  });

  test('a station that lasts only 70 percent of the catalog gives a shorter forecast', () => {
    const base = buildPlan(input({ days, devices: [station, router] }));
    const samples = Array.from({ length: 8 }, (_, i) => discharge(0.7, { day: i }));
    const learned = buildPlan(input({ days, devices: withPersonalEstimates([station, router], samples, NOW) }));
    const before = base.forecasts.find((f) => f.deviceId === 'router')?.autonomyH ?? 0;
    const after = learned.forecasts.find((f) => f.deviceId === 'router')?.autonomyH ?? 0;
    expect(after / before).toBeGreaterThan(0.66);
    expect(after / before).toBeLessThan(0.74);
  });

  test('the spread in hours follows the relative sigma', () => {
    expect(forecastSpreadHours(10, { capacityScale: 0.7, chargeRateScale: 1, sigma: 0.12, n: 8 })).toBe(1.2);
    expect(forecastSpreadHours(10, undefined)).toBe(2.5);
  });
});

describe('samples from readings', () => {
  const router = device({ id: 'router', name: 'Router', kind: 'router', drawW: 12, priority: 1, poweredBy: 'station' });
  const laptop = device({ id: 'laptop', name: 'Laptop', kind: 'laptop', drawW: 40, priority: 3, poweredBy: 'station' });
  const days = [offDay('2026-12-05', ['18:00', '22:00'])];

  test('the load is the draw of the device and of everything it powers', () => {
    expect(subtreeDrawW([station, router, laptop], 'station')).toBe(52);
    expect(subtreeDrawW([station, router], 'router')).toBe(12);
  });

  test('a reading pair inside one planned outage makes a sample', () => {
    const sample = dischargeSampleFromReadings({
      device: station,
      devices: [station, router],
      days,
      from: { level: 0.9, at: '2026-12-05T18:10:00+02:00' },
      to: { level: 0.5, at: '2026-12-05T21:10:00+02:00' },
    });
    expect(sample).toMatchObject({ kind: 'discharge', loadW: 12, fromLevel: 0.9, toLevel: 0.5 });
  });

  test('an interval that reaches out of the outage is not clean', () => {
    expect(insidePlannedOutage(days, '2026-12-05T17:00:00+02:00', '2026-12-05T20:00:00+02:00')).toBe(false);
    expect(
      dischargeSampleFromReadings({
        device: station,
        devices: [station, router],
        days,
        from: { level: 0.9, at: '2026-12-05T17:00:00+02:00' },
        to: { level: 0.5, at: '2026-12-05T20:00:00+02:00' },
      }),
    ).toBeNull();
  });

  test('a device that powers nothing gives no discharge sample', () => {
    expect(
      dischargeSampleFromReadings({
        device: station,
        devices: [station],
        days,
        from: { level: 0.9, at: '2026-12-05T18:10:00+02:00' },
        to: { level: 0.5, at: '2026-12-05T21:10:00+02:00' },
      }),
    ).toBeNull();
  });

  test('a charge sample keeps the charger power', () => {
    const sample = chargeSampleFromReadings({
      device: station,
      from: { level: 0.2, at: '2026-12-05T13:00:00+02:00' },
      to: { level: 0.7, at: '2026-12-05T14:00:00+02:00' },
      inputW: 60,
    });
    expect(sample).toMatchObject({ kind: 'charge', inputW: 60 });
  });
});
