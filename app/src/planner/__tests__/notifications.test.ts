import { buildPlan } from '../buildPlan';
import { buildNotificationSchedule, MAX_NOTIFICATIONS, reconcileNotifications } from '../notifications';
import type { PlannedNotification } from '../notifications';
import type { Device } from '../../domain/types';
import { device, input, makeDay, offDay } from '../testing/builders';

const station = device({ id: 'station', name: 'Station', kind: 'power_station', capacityWh: 512, level: 0.3, chargeInputW: 300, priority: 2 });
const router = device({ id: 'router', name: 'Router', kind: 'router', drawW: 12, priority: 1, poweredBy: 'station' });
const evening = [offDay('2026-12-05', ['18:00', '22:00'])];
const hm = (iso: string): string => iso.slice(11, 16);

function schedule(devices: Device[], days = evening, extra: Partial<Parameters<typeof input>[0]> = {}, prefs = { leadMinutes: 30 } as Parameters<typeof buildNotificationSchedule>[0]['prefs']) {
  const request = input({ devices, days, ...extra });
  const plan = buildPlan(request);
  return buildNotificationSchedule({ now: request.now, days, plan, devices, prefs });
}

describe('buildNotificationSchedule', () => {
  test('warns 30 minutes before the outage and says what to check', () => {
    const list = schedule([station, router]);
    const warning = list.find((n) => n.kind === 'before_off');
    expect(warning).toMatchObject({
      id: 'before_off:2026-12-05T18:00:00+02:00',
      titleKey: 'notify.beforeOff.title',
      bodyKey: 'notify.beforeOff.body',
      extraKey: 'notify.beforeOff.check',
    });
    expect(hm(warning?.at ?? '')).toBe('17:30');
    expect(warning?.params).toEqual({ minutes: 30, time: '18:00', until: '22:00', devices: 'Station' });
  });

  test('reminds about charging at the moment the plan says to start', () => {
    const list = schedule([station, router]);
    const charge = list.filter((n) => n.kind === 'charge');
    expect(charge.length).toBeGreaterThan(0);
    expect(charge.every((n) => n.titleKey === 'notify.charge.title')).toBe(true);
    expect(charge[0].params).toMatchObject({ devices: 'Station' });
  });

  test('says when the light is due back, unless a charge reminder already covers that minute', () => {
    const list = schedule([station, router]);
    const atTen = list.filter((n) => hm(n.at) === '22:00');
    expect(atTen).toHaveLength(1);
    expect(atTen[0].kind).toBe('charge');
    const noDevices = schedule([]);
    expect(noDevices.find((n) => n.kind === 'power_back')).toMatchObject({ at: '2026-12-05T22:00:00+02:00', params: { time: '22:00' } });
  });

  test('is sorted by time and has stable unique ids', () => {
    const list = schedule([station, router], [offDay('2026-12-05', ['18:00', '22:00']), offDay('2026-12-06', ['10:00', '14:00']), offDay('2026-12-07', ['02:00', '06:00'])]);
    const times = list.map((n) => n.at);
    expect([...times].sort()).toEqual(times);
    expect(new Set(list.map((n) => n.id)).size).toBe(list.length);
    expect(schedule([station, router])).toEqual(schedule([station, router]));
  });

  test('uses a softer text for a possible outage', () => {
    const days = [makeDay('2026-12-05', [['18:00', '22:00', 'maybe']])];
    const warning = schedule([], days).find((n) => n.kind === 'before_off');
    expect(warning).toMatchObject({ titleKey: 'notify.beforeOff.titleMaybe', bodyKey: 'notify.beforeOff.bodyMaybe' });
  });

  test('does not claim an end when the schedule ends before the outage does', () => {
    const days = [offDay('2026-12-05', ['20:00', '24:00'])];
    const warning = schedule([], days).find((n) => n.kind === 'before_off');
    expect(warning?.bodyKey).toBe('notify.beforeOff.bodyOpen');
    expect(warning?.params).not.toHaveProperty('until');
  });

  test('the lead time is the user setting, and 0 turns the warning off', () => {
    const fifteen = schedule([], evening, {}, { leadMinutes: 15 }).find((n) => n.kind === 'before_off');
    expect(hm(fifteen?.at ?? '')).toBe('17:45');
    expect(schedule([], evening, {}, { leadMinutes: 0 }).some((n) => n.kind === 'before_off')).toBe(false);
  });

  test('skips a warning whose time has already passed', () => {
    const request = input({ now: '2026-12-05T17:50:00+02:00', devices: [], days: evening });
    const plan = buildPlan(request);
    const list = buildNotificationSchedule({ now: request.now, days: evening, plan, devices: [], prefs: { leadMinutes: 30 } });
    expect(list.some((n) => n.kind === 'before_off')).toBe(false);
  });

  test('respects quiet hours that wrap over midnight', () => {
    const days = [offDay('2026-12-05', ['02:30', '05:00'], ['18:00', '22:00'])];
    const request = input({ now: '2026-12-04T22:00:00+02:00', devices: [], days: [makeDay('2026-12-04', []), ...days] });
    const plan = buildPlan(request);
    const list = buildNotificationSchedule({
      now: request.now,
      days: request.days,
      plan,
      devices: [],
      prefs: { leadMinutes: 30, quietHours: { start: '23:00', end: '07:00' } },
    });
    const warnings = list.filter((n) => n.kind === 'before_off').map((n) => hm(n.at));
    expect(warnings).toEqual(['17:30']);
  });

  test('can switch charge reminders off', () => {
    const list = schedule([station, router], evening, {}, { leadMinutes: 30, chargeReminders: false });
    expect(list.some((n) => n.kind === 'charge' || n.kind === 'power_back')).toBe(false);
    expect(list.some((n) => n.kind === 'before_off')).toBe(true);
  });

  test('stays below the iOS limit of pending notifications', () => {
    const days = Array.from({ length: 3 }, (_, i) => makeDay(`2026-12-0${5 + i}`, Array.from({ length: 12 }, (_, k) => [`${String(k * 2).padStart(2, '0')}:00`, `${String(k * 2).padStart(2, '0')}:30`, 'off'] as ['00:00', '00:30', 'off'])));
    const list = schedule([], days);
    expect(list.length).toBeLessThanOrEqual(MAX_NOTIFICATIONS);
    expect(list.length).toBeGreaterThan(20);
  });

  test('sends nothing in an emergency, the screen carries the plan', () => {
    expect(schedule([station, router], evening, { powerNow: 'off', now: '2026-12-05T13:00:00+02:00' }).length).toBe(0);
  });

  test('a charge reminder today does not hide "the light is back" tomorrow at the same minute (T-013 review)', () => {
    const days = [makeDay('2026-12-05', [['14:00', '16:00', 'off']]), makeDay('2026-12-06', [['14:00', '16:00', 'off']])];
    const plan = {
      mode: 'normal',
      generatedAt: '2026-12-05T13:00:00+02:00',
      actions: [
        {
          id: 'charge:station:2026-12-05T16:00:00+02:00',
          at: '2026-12-05T16:00:00+02:00',
          kind: 'charge',
          deviceId: 'station',
          targetLevel: 1,
          durationMin: 60,
          reasonKey: 'plan.reason.baseline',
          reasonParams: {},
        },
      ],
      forecasts: [],
      warnings: [],
    } as unknown as Parameters<typeof buildNotificationSchedule>[0]['plan'];
    const list = buildNotificationSchedule({ now: '2026-12-05T13:00:00+02:00', days, plan, devices: [station], prefs: { leadMinutes: 30 } });
    const at = (kind: string) => list.filter((n) => n.kind === kind).map((n) => n.at);
    expect(at('charge')).toEqual(['2026-12-05T16:00:00+02:00']);
    expect(at('power_back')).toEqual(['2026-12-06T16:00:00+02:00']);
  });

  test('an outage cut by the 48-hour horizon still says when it ends if the schedule shows it (T-013 review)', () => {
    // Now 13:00 on the 5th, the horizon ends 13:00 on the 7th; the outage on the 7th is 12:00-16:00.
    const days = [makeDay('2026-12-05', []), makeDay('2026-12-06', []), makeDay('2026-12-07', [['12:00', '16:00', 'off']])];
    const list = schedule([station, router], days, { now: '2026-12-05T13:00:00+02:00', horizonHours: 48 });
    const warning = list.find((n) => n.id === 'before_off:2026-12-07T12:00:00+02:00');
    expect(warning?.bodyKey).toBe('notify.beforeOff.body');
    expect(warning?.params).toMatchObject({ time: '12:00', until: '16:00' });
  });
});

describe('reconcileNotifications', () => {
  const a: PlannedNotification = { id: 'a', kind: 'before_off', at: '2026-12-05T17:30:00+02:00', titleKey: 't', bodyKey: 'b', params: { time: '18:00' } };
  const b: PlannedNotification = { id: 'b', kind: 'power_back', at: '2026-12-05T22:00:00+02:00', titleKey: 't', bodyKey: 'b', params: { time: '22:00' } };

  test('nothing changes when nothing changed', () => {
    expect(reconcileNotifications([a, b], [a, b])).toEqual({ cancel: [], schedule: [] });
  });

  test('a changed time replaces only that notification', () => {
    const moved = { ...a, at: '2026-12-05T15:30:00+02:00', params: { time: '16:00' } };
    expect(reconcileNotifications([a, b], [moved, b])).toEqual({ cancel: ['a'], schedule: [moved] });
  });

  test('new ones are scheduled, gone ones are cancelled', () => {
    const c = { ...b, id: 'c' };
    expect(reconcileNotifications([a, b], [a, c])).toEqual({ cancel: ['b'], schedule: [c] });
  });
});
