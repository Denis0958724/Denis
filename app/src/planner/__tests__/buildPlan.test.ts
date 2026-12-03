import { buildPlan } from '../buildPlan';
import type { Device, Plan, PlanAction } from '../../domain/types';
import { device, emergencyDay, input, makeDay, offDay } from '../testing/builders';

const station = device({ id: 'station', name: 'Station', kind: 'power_station', capacityWh: 512, level: 0.3, chargeInputW: 300, priority: 2 });
const router = device({ id: 'router', name: 'Router', kind: 'router', drawW: 12, priority: 1, poweredBy: 'station' });
const evening = [offDay('2026-12-05', ['18:00', '22:00'])];

const charges = (plan: Plan, deviceId: string): PlanAction[] => plan.actions.filter((a) => a.kind === 'charge' && a.deviceId === deviceId);
const hm = (iso: string): string => iso.slice(11, 16);
const warningKeys = (plan: Plan): string[] => plan.warnings.map((w) => w.key);

describe('normal mode', () => {
  test('a station that feeds the router is charged right away, to full, for the evening outage', () => {
    const plan = buildPlan(input({ days: evening, devices: [station, router] }));
    expect(plan.mode).toBe('normal');
    const [first] = charges(plan, 'station');
    expect(hm(first.at)).toBe('13:00');
    expect(first.targetLevel).toBe(1);
    expect(first.durationMin).toBeGreaterThanOrEqual(80);
    expect(first.durationMin).toBeLessThanOrEqual(83);
    expect(first.reasonKey).toBe('plan.reason.feedsDevice');
    expect(first.reasonParams).toEqual({ device: 'Router', time: '18:00' });
  });

  test('the router survives the outage and the forecast says so', () => {
    const plan = buildPlan(input({ days: evening, devices: [station, router] }));
    const forecast = plan.forecasts.find((f) => f.deviceId === 'router');
    expect(forecast?.runsUntil).toBeNull();
    expect(forecast?.autonomyH).toBeCloseTo(10.88, 1);
  });

  test('the station is topped up again after the outage ends', () => {
    const plan = buildPlan(input({ days: evening, devices: [station, router] }));
    const second = charges(plan, 'station')[1];
    expect(hm(second.at)).toBe('22:00');
    expect(second.reasonKey).toBe('plan.reason.baseline');
  });

  test('no devices gives an empty plan', () => {
    const plan = buildPlan(input({ days: evening, devices: [] }));
    expect(plan.actions).toEqual([]);
    expect(plan.forecasts).toEqual([]);
    expect(plan.mode).toBe('normal');
  });

  test('a full station needs no charging before the outage', () => {
    const plan = buildPlan(input({ days: evening, devices: [{ ...station, level: 1 }, router] }));
    expect(charges(plan, 'station').filter((a) => hm(a.at) < '18:00')).toEqual([]);
  });

  test('a short window of light gives a partial charge and a warning', () => {
    const plan = buildPlan(
      input({
        now: '2026-12-05T20:00:00+02:00',
        days: [offDay('2026-12-05', ['13:30', '20:00'], ['20:30', '23:00'])],
        devices: [{ ...station, level: 0.1, levelAt: '2026-12-05T19:59:00+02:00' }, router],
      }),
    );
    const partial = plan.warnings.find((w) => w.key === 'plan.warning.partialCharge');
    expect(partial?.params).toMatchObject({ device: 'Station', time: '20:30' });
    const first = charges(plan, 'station')[0];
    expect(first.durationMin).toBe(30);
    expect(first.targetLevel).toBeLessThan(1);
  });

  test('an outage in progress means no charging until the light returns', () => {
    const plan = buildPlan(input({ now: '2026-12-05T19:00:00+02:00', powerNow: 'off', days: evening, devices: [station, router] }));
    expect(plan.mode).toBe('normal');
    expect(charges(plan, 'station').every((a) => hm(a.at) >= '22:00')).toBe(true);
  });

  test('a "maybe" window is planned for like an outage', () => {
    const plan = buildPlan(input({ days: [makeDay('2026-12-05', [['18:00', '22:00', 'maybe']])], devices: [station, router] }));
    expect(charges(plan, 'station')[0].reasonParams).toMatchObject({ time: '18:00' });
  });

  test('the next day is planned too when the horizon is 48 hours', () => {
    const days = [offDay('2026-12-05', ['18:00', '22:00']), offDay('2026-12-06', ['10:00', '14:00']), offDay('2026-12-07', ['10:00', '14:00'])];
    const plan = buildPlan(input({ horizonHours: 48, days, devices: [station, router] }));
    const times = charges(plan, 'station').map((a) => hm(a.at));
    expect(times).toContain('13:00');
    expect(times).toContain('22:00');
    expect(plan.warnings.map((w) => w.key)).not.toContain('plan.warning.horizonShort');
  });

  test('a day without a published schedule shortens the horizon and says so', () => {
    const plan = buildPlan(input({ days: evening, devices: [station, router] }));
    expect(plan.warnings).toContainEqual({ key: 'plan.warning.horizonShort', params: { until: '24:00' } });
  });
});

describe('charge targets', () => {
  test('a device with a low priority is charged to what the outage needs, not to full', () => {
    const laptop = device({ id: 'laptop', name: 'Laptop', kind: 'laptop', capacityWh: 50, level: 0.5, chargeInputW: 65, drawW: 5, priority: 3 });
    const plan = buildPlan(input({ days: evening, devices: [laptop] }));
    expect(charges(plan, 'laptop')[0].targetLevel).toBe(0.8);
  });

  test('a heavy load raises the target above the baseline', () => {
    const laptop = device({ id: 'laptop', name: 'Laptop', kind: 'laptop', capacityWh: 50, level: 0.5, chargeInputW: 65, drawW: 40, priority: 3 });
    const plan = buildPlan(input({ days: evening, devices: [laptop] }));
    expect(charges(plan, 'laptop')[0].targetLevel).toBe(1);
  });

  test('personal estimates change the time to charge', () => {
    const plain = buildPlan(input({ days: evening, devices: [station, router] }));
    const personal = buildPlan(
      input({ days: evening, devices: [{ ...station, personal: { capacityScale: 0.8, chargeRateScale: 1, sigma: 0.5, n: 6 } }, router] }),
    );
    const before = charges(plain, 'station')[0].durationMin ?? 0;
    const after = charges(personal, 'station')[0].durationMin ?? 0;
    expect(after).toBeLessThan(before);
    expect(after).toBeGreaterThanOrEqual(64);
    expect(after).toBeLessThanOrEqual(67);
  });

  test('a power bank with nothing to power is idle and has no run time', () => {
    const bank = device({ id: 'bank', name: 'Bank', kind: 'powerbank', capacityWh: 40, level: 0.5, chargeInputW: 18, priority: 2 });
    const plan = buildPlan(input({ days: evening, devices: [bank] }));
    const forecast = plan.forecasts.find((f) => f.deviceId === 'bank');
    expect(forecast).toMatchObject({ idle: true, runsUntil: null, autonomyH: null });
  });
});

describe('outlet limit and priorities', () => {
  const a = device({ id: 'a', name: 'A', kind: 'power_station', capacityWh: 500, level: 0.2, chargeInputW: 300, priority: 1 });
  const b = device({ id: 'b', name: 'B', kind: 'power_station', capacityWh: 500, level: 0.2, chargeInputW: 300, priority: 2 });
  const days = [offDay('2026-12-05', ['20:00', '23:00'])];

  test('with a 400 W limit the devices charge one after another, the more important first', () => {
    const plan = buildPlan(input({ days, devices: [b, a], prefs: { leadMinutes: 30, outletLimitW: 400 } }));
    const [first] = charges(plan, 'a');
    const [second] = charges(plan, 'b');
    expect(hm(first.at)).toBe('13:00');
    const firstEnd = Date.parse(first.at) + (first.durationMin ?? 0) * 60_000;
    expect(Date.parse(second.at)).toBeGreaterThanOrEqual(firstEnd);
  });

  test('when the socket frees up the planner says which device to unplug', () => {
    const plan = buildPlan(input({ days, devices: [a, b], prefs: { leadMinutes: 30, outletLimitW: 400 } }));
    const unplug = plan.actions.find((x) => x.kind === 'unplug');
    expect(unplug).toMatchObject({ deviceId: 'a', reasonKey: 'plan.reason.outletBusy', reasonParams: { device: 'B' } });
  });

  test('without a limit both charge at the same time', () => {
    const plan = buildPlan(input({ days, devices: [a, b] }));
    expect(hm(charges(plan, 'a')[0].at)).toBe('13:00');
    expect(hm(charges(plan, 'b')[0].at)).toBe('13:00');
  });

  test('a station that powers the router counts as priority 1 for the socket', () => {
    const feeder = device({ id: 'feeder', name: 'Feeder', kind: 'power_station', capacityWh: 500, level: 0.2, chargeInputW: 300, priority: 3 });
    const link = device({ id: 'link', name: 'Link', kind: 'router', drawW: 10, priority: 1, poweredBy: 'feeder' });
    const other = device({ id: 'other', name: 'Other', kind: 'power_station', capacityWh: 500, level: 0.2, chargeInputW: 300, priority: 2 });
    const plan = buildPlan(input({ days, devices: [other, feeder, link], prefs: { leadMinutes: 30, outletLimitW: 400 } }));
    expect(hm(charges(plan, 'feeder')[0].at)).toBe('13:00');
    expect(hm(charges(plan, 'other')[0].at)).not.toBe('13:00');
  });

  test('a charger stronger than the limit is clamped to it, not skipped', () => {
    const plan = buildPlan(input({ days, devices: [a], prefs: { leadMinutes: 30, outletLimitW: 150 } }));
    const [first] = charges(plan, 'a');
    expect(hm(first.at)).toBe('13:00');
    expect(first.durationMin).toBeGreaterThan(170);
  });
});

describe('capacity that is not enough', () => {
  const small = device({ id: 'station', name: 'Station', kind: 'power_station', capacityWh: 100, level: 0.5, chargeInputW: 100, priority: 2 });
  const laptop = device({ id: 'laptop', name: 'Laptop', kind: 'laptop', drawW: 50, priority: 3, poweredBy: 'station' });
  const router20 = device({ id: 'router', name: 'Router', kind: 'router', drawW: 20, priority: 1, poweredBy: 'station' });
  const days = [offDay('2026-12-05', ['18:00', '24:00'])];

  test('switching off the laptop keeps the router alive longer', () => {
    const plan = buildPlan(input({ days, devices: [small, laptop, router20] }));
    const economy = plan.actions.find((a) => a.kind === 'switch_to_economy');
    expect(economy).toMatchObject({ deviceId: 'laptop', reasonKey: 'plan.reason.economyExtends' });
    expect(hm(economy?.at ?? '')).toBe('18:00');
    const forecast = plan.forecasts.find((f) => f.deviceId === 'router');
    expect(hm(forecast?.runsUntil ?? '')).toBe('19:12');
    expect(hm(forecast?.economyRunsUntil ?? '')).toBe('22:15');
  });

  test('the user is told once that the router will not last', () => {
    const plan = buildPlan(input({ days, devices: [small, laptop, router20] }));
    const warnings = plan.warnings.filter((w) => w.key === 'plan.warning.willNotLast');
    expect(warnings).toHaveLength(1);
    expect(warnings[0].params).toEqual({ device: 'Router', time: '22:15' });
  });

  test('economy that does not help is not suggested', () => {
    const plan = buildPlan(input({ days, devices: [small, router20] }));
    expect(plan.actions.some((a) => a.kind === 'switch_to_economy')).toBe(false);
    expect(warningKeys(plan)).toContain('plan.warning.willNotLast');
  });

  test('a router with no battery and no backup is reported, not hidden', () => {
    const bare = device({ id: 'bare', name: 'Bare router', kind: 'router', drawW: 10, priority: 1 });
    const plan = buildPlan(input({ days: evening, devices: [bare] }));
    expect(plan.warnings).toContainEqual({ key: 'plan.warning.noBackup', params: { device: 'Bare router' } });
    expect(hm(plan.forecasts[0].runsUntil ?? '')).toBe('18:00');
  });
});

describe('unplanned outages and missing schedules', () => {
  const laptop = device({ id: 'laptop', name: 'Laptop', kind: 'laptop', drawW: 40, priority: 3, poweredBy: 'station' });
  const half = { ...station, capacityWh: 500, level: 0.5 };

  test('the user reports no light while the schedule says light: emergency mode', () => {
    const plan = buildPlan(input({ powerNow: 'off', days: [offDay('2026-12-05', ['20:00', '23:00'])], devices: [half, laptop, router] }));
    expect(plan.mode).toBe('emergency');
    expect(plan.actions.some((a) => a.kind === 'charge')).toBe(false);
    const economy = plan.actions.find((a) => a.kind === 'switch_to_economy');
    expect(economy?.deviceId).toBe('laptop');
    const forecast = plan.forecasts.find((f) => f.deviceId === 'router');
    expect(hm(forecast?.runsUntil ?? '')).toBe('17:05');
    expect(forecast?.economyRunsUntil).not.toBeNull();
    expect(Date.parse(forecast?.economyRunsUntil ?? '')).toBeGreaterThan(Date.parse(forecast?.runsUntil ?? ''));
  });

  test('a confirmed outage with no answer from the user is an emergency', () => {
    const plan = buildPlan(input({ powerNow: 'unknown', outageConfirmed: true, days: evening, devices: [station, router] }));
    expect(plan.mode).toBe('emergency');
  });

  test('the user says there is light, so a confirmed outage no longer rules the plan', () => {
    const plan = buildPlan(input({ powerNow: 'on', outageConfirmed: true, days: evening, devices: [station, router] }));
    expect(plan.mode).toBe('normal');
  });

  test('no schedule at all: charge the important things now', () => {
    const plan = buildPlan(input({ days: [], devices: [station, router] }));
    expect(plan.mode).toBe('economy');
    expect(warningKeys(plan)).toContain('plan.warning.noSchedule');
    const [first] = charges(plan, 'station');
    expect(hm(first.at)).toBe('13:00');
    expect(first.reasonKey).toBe('plan.reason.unknownSchedule');
  });

  test('emergency shutdowns without the user saying anything: charge now, do not assume the light is out', () => {
    const plan = buildPlan(input({ powerNow: 'unknown', days: [emergencyDay('2026-12-05')], devices: [station, router] }));
    expect(plan.mode).toBe('economy');
  });

  test('emergency shutdowns and the user reports no light: emergency mode', () => {
    const plan = buildPlan(input({ powerNow: 'off', days: [emergencyDay('2026-12-05')], devices: [station, router] }));
    expect(plan.mode).toBe('emergency');
  });

  test('the user has light although the schedule says outage: charge now and flag the mismatch', () => {
    const plan = buildPlan(input({ now: '2026-12-05T19:00:00+02:00', powerNow: 'on', days: evening, devices: [station, router] }));
    expect(plan.mode).toBe('economy');
    expect(warningKeys(plan)).toContain('plan.warning.scheduleMismatch');
    expect(hm(charges(plan, 'station')[0].at)).toBe('19:00');
    expect(charges(plan, 'station')[0].reasonKey).toBe('plan.reason.scheduleMismatch');
  });

  test('a high risk of an unplanned outage turns on the charge-now mode', () => {
    const plan = buildPlan(input({ risk: 'high', days: evening, devices: [station, router] }));
    expect(plan.mode).toBe('economy');
    expect(charges(plan, 'station')[0].reasonKey).toBe('plan.reason.highRisk');
  });
});

describe('stale levels and broken data', () => {
  test('an old level is rolled forward with the schedule and the user is told', () => {
    const plan = buildPlan(
      input({
        now: '2026-12-05T15:00:00+02:00',
        days: [offDay('2026-12-05', ['11:00', '13:00'], ['19:00', '22:00'])],
        devices: [{ ...station, level: 0.5, levelAt: '2026-12-05T10:00:00+02:00' }, router],
      }),
    );
    expect(plan.warnings).toContainEqual({ key: 'plan.warning.staleLevel', params: { device: 'Station', hours: 5 } });
    const duration = charges(plan, 'station')[0].durationMin ?? 0;
    expect(duration).toBeGreaterThanOrEqual(64);
    expect(duration).toBeLessThanOrEqual(66);
  });

  test('a loop in the power chain is cut and reported', () => {
    const x = device({ id: 'x', name: 'X', kind: 'power_station', capacityWh: 100, level: 0.5, chargeInputW: 100, poweredBy: 'y' });
    const y = device({ id: 'y', name: 'Y', kind: 'power_station', capacityWh: 100, level: 0.5, chargeInputW: 100, poweredBy: 'x' });
    const plan = buildPlan(input({ days: evening, devices: [x, y] }));
    expect(warningKeys(plan)).toContain('plan.warning.powerCycle');
  });

  test('an unknown poweredBy is ignored', () => {
    const lost = device({ id: 'lost', name: 'Lost', kind: 'router', drawW: 5, priority: 1, poweredBy: 'ghost' });
    expect(() => buildPlan(input({ days: evening, devices: [lost] }))).not.toThrow();
  });
});

describe('properties', () => {
  const laptop = device({ id: 'laptop', name: 'Laptop', kind: 'laptop', capacityWh: 50, level: 0.3, chargeInputW: 65, drawW: 30, priority: 3, poweredBy: 'station' });
  const cases: { name: string; devices: Device[]; days: ReturnType<typeof offDay>[]; powerNow?: 'on' | 'off' | 'unknown' }[] = [
    { name: 'station and router', devices: [station, router], days: evening },
    { name: 'three devices', devices: [station, router, laptop], days: evening },
    { name: 'emergency', devices: [station, router, laptop], days: evening, powerNow: 'off' },
    { name: 'no schedule', devices: [station, router, laptop], days: [] },
  ];

  test.each(cases)('$name: actions are sorted, valid and refer to real devices', ({ devices, days, powerNow }) => {
    const plan = buildPlan(input({ devices, days, powerNow: powerNow ?? 'on' }));
    const ids = new Set(devices.map((d) => d.id));
    const times = plan.actions.map((a) => a.at);
    expect([...times].sort()).toEqual(times);
    for (const action of plan.actions) {
      expect(ids.has(action.deviceId)).toBe(true);
      expect(action.reasonKey.startsWith('plan.reason.')).toBe(true);
      if (action.targetLevel !== undefined) {
        expect(action.targetLevel).toBeGreaterThanOrEqual(0);
        expect(action.targetLevel).toBeLessThanOrEqual(1);
      }
    }
    for (const forecast of plan.forecasts) expect(ids.has(forecast.deviceId)).toBe(true);
  });

  test.each(cases)('$name: the result does not depend on the order of the devices', ({ devices, days, powerNow }) => {
    const forward = buildPlan(input({ devices, days, powerNow: powerNow ?? 'on' }));
    const backward = buildPlan(input({ devices: [...devices].reverse(), days, powerNow: powerNow ?? 'on' }));
    expect(backward).toEqual(forward);
  });

  test('the input is never modified', () => {
    const request = input({ devices: [station, router, laptop], days: evening });
    const copy = JSON.parse(JSON.stringify(request));
    buildPlan(request);
    expect(request).toEqual(copy);
  });

  test('the same input always gives the same plan', () => {
    const request = input({ devices: [station, router, laptop], days: evening });
    expect(buildPlan(request)).toEqual(buildPlan(request));
  });
});
