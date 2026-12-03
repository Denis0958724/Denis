// Planner scenarios on real schedules (T-011). Data: app/src/planner/testing/real (exported from
// server/tests/fixtures by the server parsers). Kyiv on 2 December 2026 had 18-21.5 hours without power per
// queue, so these are hard cases, not textbook ones.

import type { Device, Plan, PlannerInput, ScheduleDay } from '../../domain/types';
import { buildPlan } from '../buildPlan';
import {
  at,
  CHAIN_OUTLET_LIMIT_W,
  daysOf,
  DEVICE_SETS,
  DNIPRO_CEK,
  DNIPRO_DNEM,
  KYIV,
  KYIV_EMERGENCY,
  LVIV,
  queues,
  scheduledPower,
  TOMORROW,
} from '../testing/real/load';
import { parseIso } from '../time';

const STATION_SET = DEVICE_SETS['station feeds router, phone, laptop'];
const POWER_BANK_SET = DEVICE_SETS['power bank feeds router, lamp'];
const CHAIN_SET = DEVICE_SETS['station, ups, router chain with outlet limit'];

function plan(days: ScheduleDay[], now: string, devices: Device[], extra: Partial<PlannerInput> = {}): Plan {
  return buildPlan({
    now,
    horizonHours: 24,
    days,
    powerNow: scheduledPower(days, parseIso(now)),
    risk: 'low',
    devices,
    prefs: { leadMinutes: 30 },
    ...extra,
  });
}

const hm = (iso: string): string => iso.slice(11, 16);
const charge = (p: Plan, id: string) => p.actions.find((a) => a.kind === 'charge' && a.deviceId === id);
const forecast = (p: Plan, id: string) => p.forecasts.find((f) => f.deviceId === id);
const warning = (p: Plan, key: string, device?: string) =>
  p.warnings.find((w) => w.key === key && (device === undefined || w.params.device === device));

describe('Kyiv, queue 1.1, 2 December: light 05:00-07:30, then 10 hours without it', () => {
  const days = daysOf(KYIV, '1.1');
  const now = at('05:10');

  test('the schedule says there is light now, so the plan is a normal one', () => {
    expect(scheduledPower(days, parseIso(now))).toBe('on');
    expect(plan(days, now, STATION_SET(now)).mode).toBe('normal');
  });

  test('the station that feeds the router is charged to full right away and finishes before 07:30', () => {
    const action = charge(plan(days, now, STATION_SET(now)), 'station');
    expect(action).toBeDefined();
    expect(hm(action!.at)).toBe('05:10');
    expect(action!.targetLevel).toBe(1);
    // 0.65 of 512 Wh at 300 W x 0.88 is about 76 minutes.
    expect(action!.durationMin).toBeGreaterThanOrEqual(74);
    expect(action!.durationMin).toBeLessThanOrEqual(78);
    expect(parseIso(action!.at) + action!.durationMin! * 60_000).toBeLessThanOrEqual(parseIso(at('07:30')));
    expect(action!.reasonKey).toBe('plan.reason.feedsDevice');
    expect(action!.reasonParams).toEqual({ device: 'Роутер', time: '07:30' });
  });

  test('the phone and the laptop are charged in the same window, with no outlet limit at the same time', () => {
    const p = plan(days, now, STATION_SET(now));
    expect(hm(charge(p, 'phone')!.at)).toBe('05:10');
    expect(hm(charge(p, 'laptop')!.at)).toBe('05:10');
    expect(p.actions.some((a) => a.kind === 'unplug')).toBe(false);
  });

  test('the router lasts through the whole day on the 512 Wh station, no warnings', () => {
    const p = plan(days, now, STATION_SET(now));
    expect(forecast(p, 'router')?.runsUntil).toBeNull();
    expect(warning(p, 'plan.warning.willNotLast')).toBeUndefined();
    expect(p.actions.some((a) => a.kind === 'switch_to_economy')).toBe(false);
  });

  test('a 74 Wh power bank cannot carry the router through 10 hours, and the plan says when it stops', () => {
    const p = plan(days, now, POWER_BANK_SET(now));
    const pb = charge(p, 'pb');
    expect(hm(pb!.at)).toBe('05:10');
    expect(pb!.targetLevel).toBe(1);
    const until = forecast(p, 'router')?.runsUntil;
    expect(until).not.toBeNull();
    // Full 74 Wh at 9 W through an 0.8 efficient output is 6.6 hours after 07:30.
    expect(hm(until!)).toBe('14:04');
    expect(warning(p, 'plan.warning.willNotLast', 'Роутер')?.params.time).toBe('14:04');
  });

  test('when the light is already gone at 08:00 nothing is charged until 17:30', () => {
    const later = at('08:00');
    const p = plan(days, later, STATION_SET(at('07:59')));
    expect(p.mode).toBe('normal');
    const charges = p.actions.filter((a) => a.kind === 'charge');
    expect(charges.length).toBeGreaterThan(0);
    expect(charges.every((a) => parseIso(a.at) >= parseIso(at('17:30')))).toBe(true);
  });
});

describe('Kyiv, outage across midnight (queue 1.1: 19:00-24:00 and 00:00-01:30 next day)', () => {
  const days = daysOf(KYIV, '1.1');
  const now = at('17:40');

  test('the two halves are one outage: the reason names 19:00 and nothing is charged at midnight', () => {
    const p = plan(days, now, STATION_SET(now));
    expect(charge(p, 'station')?.reasonParams.time).toBe('19:00');
    const midnight = parseIso(at('00:00', TOMORROW));
    const lightAgain = parseIso(at('01:30', TOMORROW));
    const inTheDark = p.actions.filter((a) => a.kind === 'charge' && parseIso(a.at) > parseIso(at('19:00')) && parseIso(a.at) < lightAgain);
    expect(inTheDark).toEqual([]);
    expect(p.actions.some((a) => parseIso(a.at) === midnight)).toBe(false);
  });

  test('charging resumes at 01:30 when the light comes back', () => {
    const p = plan(days, now, STATION_SET(now));
    const night = p.actions.filter((a) => a.kind === 'charge' && hm(a.at) === '01:30');
    expect(night.map((a) => a.deviceId)).toContain('station');
  });
});

describe('Kyiv, every one of the 60 queues', () => {
  test.each(queues(KYIV))('queue %s at 12:00: plan is built from the schedule, charges only in light', (queue) => {
    const days = daysOf(KYIV, queue);
    const now = at('12:00');
    const p = plan(days, now, STATION_SET(now));
    expect(['normal']).toContain(p.mode);
    for (const a of p.actions.filter((x) => x.kind === 'charge')) {
      expect(scheduledPower(days, parseIso(a.at))).toBe('on');
    }
  });
});

describe('Kyiv emergency at 23:27, then back to a schedule at 23:42 (a real switch the same evening)', () => {
  const queue = '3.1';
  const emergency = daysOf(KYIV_EMERGENCY, queue);
  const schedule = daysOf(KYIV, queue);

  test('the emergency status has no slots for either day', () => {
    expect(emergency.map((d) => d.status)).toEqual(['emergency', 'emergency']);
    expect(emergency.every((d) => d.slots.length === 0)).toBe(true);
  });

  test('with light now and no applicable schedule the plan charges everything important now', () => {
    const now = at('12:00');
    const p = plan(emergency, now, STATION_SET(now), { powerNow: 'on' });
    expect(p.mode).toBe('economy');
    // The schedule exists but is suspended: the reason says so, and there is no false "no schedule" warning
    // (the screen shows the emergency banner). Found in the QA pass of the demo, T-072.
    expect(warning(p, 'plan.warning.noSchedule')).toBeUndefined();
    for (const id of ['station', 'phone']) {
      const a = charge(p, id);
      expect(hm(a!.at)).toBe('12:00');
      expect(a!.targetLevel).toBe(1);
      expect(a!.reasonKey).toBe('plan.reason.emergencyStatus');
    }
  });

  test('without light during emergency outages nothing is charged and the router still has a forecast', () => {
    const now = at('12:00');
    const p = plan(emergency, now, STATION_SET(now), { powerNow: 'off' });
    expect(p.mode).toBe('emergency');
    expect(p.actions.filter((a) => a.kind === 'charge')).toEqual([]);
    expect(forecast(p, 'router')?.autonomyH).toBeGreaterThan(4);
  });

  test('the same moment with the 23:42 schedule gives a normal plan again', () => {
    const now = at('12:00');
    const before = plan(emergency, now, STATION_SET(now), { powerNow: 'on' });
    const after = plan(schedule, now, STATION_SET(now));
    expect(before.mode).toBe('economy');
    expect(after.mode).toBe('normal');
    expect(after.warnings.find((w) => w.key === 'plan.warning.noSchedule')).toBeUndefined();
  });
});

describe('Dnipro: tomorrow is not published yet (WaitingForSchedule)', () => {
  test.each([
    ['ДнЕМ', DNIPRO_DNEM],
    ['ЦЕК', DNIPRO_CEK],
  ])('%s: a 48 hour plan stops at midnight and says so', (_name, src) => {
    const days = daysOf(src, queues(src)[0]);
    expect(days.find((d) => d.date === TOMORROW)?.status).toBe('waiting');
    const now = at('12:00');
    const p = plan(days, now, STATION_SET(now), { horizonHours: 48 });
    expect(warning(p, 'plan.warning.horizonShort')?.params.until).toBe('24:00');
    const midnight = parseIso(at('00:00', TOMORROW));
    expect(p.actions.every((a) => parseIso(a.at) < midnight)).toBe(true);
  });

  test('ДнЕМ 1.1 at 12:00: the station is charged for the 16:00-22:00 outage', () => {
    const days = daysOf(DNIPRO_DNEM, '1.1');
    const now = at('12:00');
    const p = plan(days, now, STATION_SET(now));
    expect(p.mode).toBe('normal');
    expect(charge(p, 'station')?.reasonParams).toEqual({ device: 'Роутер', time: '16:00' });
    expect(forecast(p, 'router')?.runsUntil).toBeNull();
  });
});

describe('Lviv 1.1: one short outage a day', () => {
  test('a well charged household gets no warnings', () => {
    const days = daysOf(LVIV, '1.1');
    const now = at('12:00');
    const p = plan(days, now, STATION_SET(now));
    expect(p.mode).toBe('normal');
    expect(p.warnings).toEqual([]);
    expect(p.forecasts.every((f) => f.runsUntil === null)).toBe(true);
  });
});

describe('outlet limit on a real schedule (Kyiv 1.1, light 05:00-07:30)', () => {
  const days = daysOf(KYIV, '1.1');
  const now = at('05:10');
  const p = plan(days, now, CHAIN_SET(now), { prefs: { leadMinutes: 30, outletLimitW: CHAIN_OUTLET_LIMIT_W } });

  test('the station takes the whole socket first because the router hangs on it through the UPS', () => {
    const first = p.actions.find((a) => a.kind === 'charge');
    expect(first?.deviceId).toBe('station');
    expect(hm(first!.at)).toBe('05:10');
  });

  test('the laptop waits for the socket and the plan says what to unplug', () => {
    const laptop = charge(p, 'laptop');
    expect(laptop).toBeDefined();
    expect(parseIso(laptop!.at)).toBeGreaterThan(parseIso(now));
    const unplug = p.actions.find((a) => a.kind === 'unplug');
    expect(unplug?.reasonKey).toBe('plan.reason.outletBusy');
  });
});

describe('regressions of bugs from the T-010 review (tasks/T-010-planner-v0.md, R1 and R2, fixed)', () => {

  test('R1: light during a "maybe" slot keeps the real schedule and does not report a mismatch', () => {
    const real = daysOf(KYIV, '1.1');
    const days = real.map((d) =>
      d.date !== '2026-12-02'
        ? d
        : {
            ...d,
            slots: [
              { start: '00:00', end: '05:00', state: 'off' as const },
              { start: '05:00', end: '07:30', state: 'on' as const },
              { start: '07:30', end: '09:00', state: 'maybe' as const },
              { start: '09:00', end: '17:30', state: 'off' as const },
              { start: '17:30', end: '19:00', state: 'on' as const },
              { start: '19:00', end: '24:00', state: 'off' as const },
            ],
          },
    );
    const now = at('08:00');
    const p = plan(days, now, STATION_SET(now), { powerNow: 'on' });
    expect(p.mode).toBe('normal');
    expect(warning(p, 'plan.warning.scheduleMismatch')).toBeUndefined();
  });

  test('R2: an outlet limit of 0 W does not produce a charge that adds nothing', () => {
    const days = daysOf(KYIV, '1.1');
    const now = at('05:10');
    const p = plan(days, now, STATION_SET(now), { prefs: { leadMinutes: 30, outletLimitW: 0 } });
    const useless = p.actions.filter((a) => a.kind === 'charge' && a.targetLevel !== undefined && a.targetLevel <= 0.35 && a.deviceId === 'station');
    expect(useless).toEqual([]);
  });
});
