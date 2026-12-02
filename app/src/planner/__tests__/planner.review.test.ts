// Cases that came out of the independent review of the planner (R3, R6, R9, R10, R11, R12) and the day in parameters (R5).
import { buildPlan } from '../buildPlan';
import { collectSlots, getPowerStatus } from '../timeline';
import { wallToMs, whenParams } from '../time';
import { device, input, makeDay, offDay } from '../testing/builders';

const hm = (iso: string): string => iso.slice(11, 16);

describe('R3: the output of a device is limited', () => {
  test('a load above outputW is reported and the device does not feed it', () => {
    const bank = device({ id: 'bank', name: 'Bank', kind: 'powerbank', capacityWh: 100, level: 1, chargeInputW: 18, outputW: 10, priority: 1 });
    const router = device({ id: 'router', name: 'Router', kind: 'router', drawW: 20, priority: 1, poweredBy: 'bank' });
    const plan = buildPlan(input({ days: [offDay('2026-12-05', ['18:00', '22:00'])], devices: [bank, router] }));
    expect(plan.warnings).toContainEqual({ key: 'plan.warning.overload', params: { device: 'Bank', loadW: 20, outputW: 10 } });
    expect(hm(plan.forecasts.find((f) => f.deviceId === 'router')?.runsUntil ?? '')).toBe('18:00');
  });

  test('without outputW nothing is reported', () => {
    const bank = device({ id: 'bank', name: 'Bank', kind: 'powerbank', capacityWh: 100, level: 1, chargeInputW: 18, priority: 1 });
    const router = device({ id: 'router', name: 'Router', kind: 'router', drawW: 20, priority: 1, poweredBy: 'bank' });
    const plan = buildPlan(input({ days: [offDay('2026-12-05', ['18:00', '22:00'])], devices: [bank, router] }));
    expect(plan.warnings.some((w) => w.key === 'plan.warning.overload')).toBe(false);
  });
});

describe('R6: economy is proposed for every outage that needs it', () => {
  const small = device({ id: 'station', name: 'Station', kind: 'power_station', capacityWh: 100, level: 0.5, chargeInputW: 100, priority: 2 });
  const laptop = device({ id: 'laptop', name: 'Laptop', kind: 'laptop', drawW: 50, priority: 3, poweredBy: 'station' });
  const router = device({ id: 'router', name: 'Router', kind: 'router', drawW: 20, priority: 1, poweredBy: 'station' });

  test('two outages in a day, two switch-off actions', () => {
    const plan = buildPlan(input({ days: [offDay('2026-12-05', ['14:00', '17:00'], ['19:00', '22:00'])], devices: [small, laptop, router] }));
    const economy = plan.actions.filter((a) => a.kind === 'switch_to_economy').map((a) => hm(a.at));
    expect(economy).toEqual(['14:00', '19:00']);
  });

  test('an outage where nothing dies gets no action', () => {
    const plan = buildPlan(input({ days: [offDay('2026-12-05', ['14:00', '14:30'], ['19:00', '22:00'])], devices: [small, laptop, router] }));
    const economy = plan.actions.filter((a) => a.kind === 'switch_to_economy').map((a) => hm(a.at));
    expect(economy).toEqual(['19:00']);
  });
});

describe('R9: losses in a chain of batteries', () => {
  test('a router behind a UPS behind a station drains the station more than the router alone', () => {
    const station = device({ id: 'station', name: 'Station', kind: 'power_station', capacityWh: 100, level: 1, chargeInputW: 100, priority: 2 });
    const ups = device({ id: 'ups', name: 'UPS', kind: 'ups', capacityWh: 100, level: 1, chargeInputW: 50, priority: 2, poweredBy: 'station' });
    const router = device({ id: 'router', name: 'Router', kind: 'router', drawW: 10, priority: 1, poweredBy: 'ups' });
    const plan = buildPlan(input({ days: [offDay('2026-12-05', ['18:00', '24:00'])], devices: [station, ups, router] }));
    const forecast = plan.forecasts.find((f) => f.deviceId === 'router');
    // The station lasts about 7.2 h through the UPS losses, then the UPS carries on for about 8.5 h.
    expect(forecast?.autonomyH).toBeGreaterThan(15.5);
    expect(forecast?.autonomyH).toBeLessThan(15.9);
  });
});

describe('R10: stale levels do not depend on the order of devices', () => {
  test('a chain with two stale devices gives the same plan in any order', () => {
    const old = '2026-12-05T08:00:00+02:00';
    const station = device({ id: 'station', name: 'Station', kind: 'power_station', capacityWh: 300, level: 0.8, chargeInputW: 200, priority: 2, levelAt: old }, old);
    const laptop = device({ id: 'laptop', name: 'Laptop', kind: 'laptop', capacityWh: 50, level: 0.9, chargeInputW: 65, drawW: 20, priority: 3, poweredBy: 'station', levelAt: old }, old);
    const router = device({ id: 'router', name: 'Router', kind: 'router', drawW: 10, priority: 1, poweredBy: 'station' });
    const days = [offDay('2026-12-05', ['09:00', '11:00'], ['18:00', '22:00'])];
    const forward = buildPlan(input({ days, devices: [station, laptop, router] }));
    expect(buildPlan(input({ days, devices: [router, laptop, station] }))).toEqual(forward);
    expect(buildPlan(input({ days, devices: [laptop, router, station] }))).toEqual(forward);
  });
});

describe('R11: the newest version wins even across a change of the clocks', () => {
  test('instants are compared, not strings', () => {
    const early = { ...offDay('2026-10-25', ['10:00', '12:00']), fetched_at: '2026-10-25T03:30:00+03:00' };
    const late = { ...offDay('2026-10-25', ['14:00', '16:00']), fetched_at: '2026-10-25T03:10:00+02:00' };
    const slots = collectSlots([early, late]);
    expect(slots.some((s) => s.start === wallToMs('2026-10-25', '14:00'))).toBe(true);
    expect(slots.some((s) => s.start === wallToMs('2026-10-25', '10:00'))).toBe(false);
  });
});

describe('R12: timer targets', () => {
  const days = [makeDay('2026-12-05', [['16:00', '18:00', 'off'], ['18:00', '20:00', 'maybe']])];
  const at = (hmValue: string): number => wallToMs('2026-12-05', hmValue);

  test('during an outage the next light is the first "on" run, not the start of a possible outage', () => {
    const status = getPowerStatus(days, at('17:00'));
    expect(status.state).toBe('off');
    expect(status.next).toEqual({ state: 'maybe', at: at('18:00') });
    expect(status.nextOn).toBe(at('20:00'));
  });

  test('with light, the next possible outage is reported with its state', () => {
    const status = getPowerStatus(days, at('13:00'));
    expect(status.nextOn).toBeNull();
    expect(status.nextNotOn).toEqual({ state: 'off', at: at('16:00') });
  });

  test('nothing is promised beyond the data', () => {
    const status = getPowerStatus([makeDay('2026-12-05', [['16:00', '24:00', 'off']])], at('17:00'));
    expect(status.nextOn).toBeNull();
  });
});

describe('R5: the day is part of the parameters', () => {
  test('today has no context, tomorrow and later do', () => {
    const now = wallToMs('2026-12-05', '22:00');
    expect(whenParams(wallToMs('2026-12-05', '23:30'), now)).toEqual({ time: '23:30' });
    expect(whenParams(wallToMs('2026-12-06', '06:00'), now)).toEqual({ time: '06:00', context: 'tomorrow' });
    expect(whenParams(wallToMs('2026-12-07', '06:00'), now)).toEqual({ time: '06:00', context: 'later' });
  });

  test('an outage tomorrow morning is explained with "tomorrow"', () => {
    const station = device({ id: 'station', name: 'Station', kind: 'power_station', capacityWh: 512, level: 0.3, chargeInputW: 300, priority: 2 });
    const router = device({ id: 'router', name: 'Router', kind: 'router', drawW: 12, priority: 1, poweredBy: 'station' });
    const plan = buildPlan(
      input({
        now: '2026-12-05T22:00:00+02:00',
        horizonHours: 24,
        days: [makeDay('2026-12-05', []), offDay('2026-12-06', ['06:00', '09:00'])],
        devices: [{ ...station, levelAt: '2026-12-05T21:55:00+02:00' }, router],
      }),
    );
    const charge = plan.actions.find((a) => a.kind === 'charge');
    expect(charge?.reasonParams).toMatchObject({ time: '06:00', context: 'tomorrow' });
  });
});
