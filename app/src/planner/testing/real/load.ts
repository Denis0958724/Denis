// Real schedules for the planner tests (T-011). Kept outside __tests__ so Jest does not run it. The JSON files are produced from the saved raw answers in
// server/tests/fixtures by the same parsers the server runs:
//   server/.venv/Scripts/python.exe -m server.tests.export_planner_fixtures
// Do not edit the JSON by hand; re-export instead.

import type { Device, PowerNow, ScheduleDay } from '../../../domain/types';
import { fmtIso, wallToMs } from '../../time';
import dniproCek from './dnipropetrovsk_yasno_cek_20261202_2342.json';
import dniproDnem from './dnipropetrovsk_yasno_dnem_20261202_2342.json';
import kyivEmergency from './kyiv-city_yasno_20261202_2327_emergency.json';
import kyiv from './kyiv-city_yasno_20261202_2342.json';
import kyivOblast from './kyiv-oblast_dtek_20261202.json';
import lviv from './lviv_loe_20261202.json';
import odesa from './odesa_dtek_20261202.json';

export interface RealSource {
  name: string;
  sourceId: string;
  days: ScheduleDay[];
}

function source(name: string, file: { source_id: string; days: unknown[] }): RealSource {
  return { name, sourceId: file.source_id, days: file.days as ScheduleDay[] };
}

export const KYIV = source('kyiv-city yasno 23:42', kyiv);
export const KYIV_EMERGENCY = source('kyiv-city yasno 23:27 emergency', kyivEmergency);
export const DNIPRO_DNEM = source('dnipropetrovsk yasno dnem', dniproDnem);
export const DNIPRO_CEK = source('dnipropetrovsk yasno cek', dniproCek);
export const KYIV_OBLAST = source('kyiv-oblast dtek', kyivOblast);
export const ODESA = source('odesa dtek', odesa);
export const LVIV = source('lviv loe', lviv);

/** Every source whose days carry an applicable schedule today. */
export const SCHEDULE_SOURCES: RealSource[] = [KYIV, DNIPRO_DNEM, DNIPRO_CEK, KYIV_OBLAST, ODESA, LVIV];

/** The date all fixtures were fetched on; tomorrow is 2026-12-03. */
export const TODAY = '2026-12-02';
export const TOMORROW = '2026-12-03';

export function queues(src: RealSource): string[] {
  return [...new Set(src.days.map((d) => d.queue))].sort((a, b) => a.localeCompare(b, 'en', { numeric: true }));
}

export function daysOf(src: RealSource, queue: string): ScheduleDay[] {
  return src.days.filter((d) => d.queue === queue);
}

/** Kyiv wall clock to the ISO form the app passes as `now`, for example "2026-12-02T05:10:00+02:00". */
export function at(hm: string, date = TODAY): string {
  return fmtIso(wallToMs(date, hm));
}

/** A run of the same scheduled state as instants. Independent of the planner's own timeline code on purpose. */
export interface Run {
  start: number;
  end: number;
  on: boolean;
}

export function runsOf(days: ScheduleDay[]): Run[] {
  const runs: Run[] = [];
  const sorted = [...days].filter((d) => d.status === 'schedule').sort((a, b) => (a.date < b.date ? -1 : 1));
  for (const day of sorted) {
    for (const slot of day.slots) {
      const start = wallToMs(day.date, slot.start);
      const end = wallToMs(day.date, slot.end);
      const on = slot.state === 'on';
      const last = runs[runs.length - 1];
      if (last && last.on === on && Math.abs(last.end - start) <= 60_000) last.end = end;
      else runs.push({ start, end, on });
    }
  }
  return runs;
}

/** What the schedule says about power at an instant: the way the app derives powerNow when nothing else is known. */
export function scheduledPower(days: ScheduleDay[], ms: number): PowerNow {
  const run = runsOf(days).find((r) => r.start <= ms && ms < r.end);
  if (!run) return 'unknown';
  return run.on ? 'on' : 'off';
}

/** Typical household sets. levelAt is filled in by the caller so the level is never stale. */
export type DeviceSet = (levelAt: string) => Device[];

const base = (levelAt: string) => ({ levelAt, levelSource: 'manual' as const });

export const DEVICE_SETS: Record<string, DeviceSet> = {
  'station feeds router, phone, laptop': (levelAt) => [
    { ...base(levelAt), id: 'station', name: 'Станція', kind: 'power_station', capacityWh: 512, level: 0.35, chargeInputW: 300, outputW: 300, priority: 2 },
    { ...base(levelAt), id: 'router', name: 'Роутер', kind: 'router', capacityWh: null, level: 1, chargeInputW: 0, drawW: 12, priority: 1, poweredBy: 'station' },
    { ...base(levelAt), id: 'phone', name: 'Телефон', kind: 'smartphone', capacityWh: 15, level: 0.4, chargeInputW: 20, drawW: 1.2, priority: 1 },
    { ...base(levelAt), id: 'laptop', name: 'Ноутбук', kind: 'laptop', capacityWh: 60, level: 0.5, chargeInputW: 65, drawW: 18, priority: 3, poweredBy: 'station' },
  ],
  'power bank feeds router, lamp': (levelAt) => [
    { ...base(levelAt), id: 'pb', name: 'Павербанк', kind: 'powerbank', capacityWh: 74, level: 0.6, chargeInputW: 22, outputW: 22, priority: 1 },
    { ...base(levelAt), id: 'router', name: 'Роутер', kind: 'router', capacityWh: null, level: 1, chargeInputW: 0, drawW: 9, priority: 1, poweredBy: 'pb' },
    { ...base(levelAt), id: 'lamp', name: 'Ліхтар', kind: 'rechargeable_lamp', capacityWh: 10, level: 0.8, chargeInputW: 5, drawW: 3, priority: 2 },
  ],
  'station, ups, router chain with outlet limit': (levelAt) => [
    { ...base(levelAt), id: 'station', name: 'Станція', kind: 'power_station', capacityWh: 1024, level: 0.2, chargeInputW: 500, outputW: 1800, priority: 3 },
    { ...base(levelAt), id: 'ups', name: 'ДБЖ', kind: 'ups', capacityWh: 100, level: 0.9, chargeInputW: 40, outputW: 300, priority: 4, poweredBy: 'station' },
    { ...base(levelAt), id: 'router', name: 'Роутер', kind: 'router', capacityWh: null, level: 1, chargeInputW: 0, drawW: 14, priority: 1, poweredBy: 'ups' },
    { ...base(levelAt), id: 'laptop', name: 'Ноутбук', kind: 'laptop', capacityWh: 70, level: 0.3, chargeInputW: 90, drawW: 25, priority: 3 },
  ],
};

/** Outlet limit used with the chain set, so the socket really is the bottleneck. */
export const CHAIN_OUTLET_LIMIT_W = 500;
