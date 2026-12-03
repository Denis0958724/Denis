// Properties that must hold for every plan (docs/PLANNER.md, "Тесты"), checked on every queue of every real
// schedule in app/src/planner/testing/real, at several moments of the day, for several households (T-011).
// By default a fixed sample runs, so the suite stays fast (buildPlan costs 20-70 ms here, see T-010 review R13).
// The full sweep over every queue, five moments and three households: PROPS_FULL=1 npx.cmd jest props

import type { Device, Plan, PlannerInput } from '../../domain/types';
import { buildPlan } from '../buildPlan';
import {
  at,
  CHAIN_OUTLET_LIMIT_W,
  daysOf,
  DEVICE_SETS,
  KYIV_EMERGENCY,
  queues,
  type RealSource,
  runsOf,
  SCHEDULE_SOURCES,
  scheduledPower,
} from '../testing/real/load';
import { parseIso } from '../time';
import en from '../../../locales/en.json';
import uk from '../../../locales/uk.json';

const MIN = 60_000;
const FULL = process.env.PROPS_FULL === '1';
const NOWS = FULL ? ['00:30', '05:10', '12:00', '17:40', '21:15'] : ['05:10', '17:40'];

/** The sample: the first queue and one from the middle (Kyiv: four spread out), or all of them in the full sweep. */
function sampleQueues(src: RealSource): string[] {
  const all = queues(src);
  if (FULL) return all;
  const picks = src.days.length > 100 ? [0, 0.25, 0.5, 0.75] : [0, 0.5];
  return [...new Set(picks.map((p) => all[Math.floor(p * all.length)]))];
}

/**
 * Planner bugs these properties found (tasks/T-010-planner-v0.md, review j2f6). While a flag is true the affected
 * check is relaxed and a test.failing at the end of this file pins the bug. When the fix lands the pin starts
 * failing: set the flag to false and change test.failing to test.
 */
const KNOWN_BUG = {
  /** With an outlet limit, devices of equal priority swap the socket every 5-10 minutes; unplug actions repeat. */
  R14_outletThrash: false,
  /** A light window cut by the end of the horizon is treated as open, though the schedule knows when it ends. */
  R15_horizonCut: false,
  /**
   * The planner sends context "tomorrow" or "later" with a time, but several keys have no _tomorrow or _later
   * variant in app/locales, so the text shows "о 06:00" without saying the day.
   */
  R16_dayContextKeys: false,
};

/** The locale files are the contract for the planner's keys (docs/PLANNER.md, review item R7). */
const LOCALES = { uk: uk as Record<string, unknown>, en: en as Record<string, unknown> };

function hasKey(tree: Record<string, unknown>, dotted: string): boolean {
  let node: unknown = tree;
  for (const part of dotted.split('.')) {
    if (!node || typeof node !== 'object' || !(part in (node as Record<string, unknown>))) return false;
    node = (node as Record<string, unknown>)[part];
  }
  return typeof node === 'string' && node.length > 0;
}

/** A key the UI can show: present in both languages, and with the day variant when the planner sends a context. */
function missingText(key: string, params: Record<string, string | number>): string | null {
  for (const [lang, tree] of Object.entries(LOCALES)) {
    if (!hasKey(tree, key)) return `${key} is missing in ${lang}.json`;
    const context = params.context;
    if (typeof context === 'string' && !KNOWN_BUG.R16_dayContextKeys && !hasKey(tree, `${key}_${context}`)) {
      return `${key}_${context} is missing in ${lang}.json (the text would not say which day)`;
    }
  }
  return null;
}

interface Case {
  label: string;
  input: PlannerInput;
}

const planCache = new WeakMap<Case, Plan>();

/** Each case is planned once and shared by all properties. */
function planOf(c: Case): Plan {
  let p = planCache.get(c);
  if (!p) {
    p = buildPlan(c.input);
    planCache.set(c, p);
  }
  return p;
}

function cases(src: RealSource, horizonHours: 24 | 48 = 24): Case[] {
  const out: Case[] = [];
  for (const queue of sampleQueues(src)) {
    const days = daysOf(src, queue);
    for (const hm of NOWS) {
      const now = at(hm);
      for (const [setName, makeSet] of Object.entries(DEVICE_SETS)) {
        const chain = setName.includes('outlet limit');
        out.push({
          label: `${src.name} ${queue} ${hm} ${setName}`,
          input: {
            now,
            horizonHours,
            days,
            powerNow: scheduledPower(days, parseIso(now)),
            risk: 'low',
            devices: makeSet(now),
            prefs: chain ? { leadMinutes: 30, outletLimitW: CHAIN_OUTLET_LIMIT_W } : { leadMinutes: 30 },
          },
        });
      }
    }
  }
  return out;
}

function deepFreeze<T>(value: T): T {
  if (value && typeof value === 'object' && !Object.isFrozen(value)) {
    Object.freeze(value);
    for (const v of Object.values(value as Record<string, unknown>)) deepFreeze(v);
  }
  return value;
}

/** Collects all failures of one property, so a red test lists every case, not just the first. */
function check(list: Case[], fn: (c: Case, plan: Plan) => string | null): void {
  const failures: string[] = [];
  for (const c of list) {
    const problem = fn(c, planOf(c));
    if (problem) failures.push(`${c.label}: ${problem}`);
  }
  expect(failures.slice(0, 10)).toEqual([]);
}

const byId = (devices: Device[]) => new Map(devices.map((d) => [d.id, d]));

describe.each(SCHEDULE_SOURCES.map((s) => [s.name, s] as const))('%s', (_name, src) => {
  const list = cases(src);

  test('the input is not changed and the same input gives the same plan', () => {
    check(FULL ? list : list.filter((_, i) => i % 2 === 0), (c) => {
      const frozen = deepFreeze(structuredClone(c.input));
      const before = JSON.stringify(frozen);
      const a = buildPlan(frozen);
      const b = buildPlan(frozen);
      if (JSON.stringify(frozen) !== before) return 'input changed';
      return JSON.stringify(a) === JSON.stringify(b) ? null : 'two runs differ';
    });
  });

  test('the order of devices does not change the plan', () => {
    check(FULL ? list : list.filter((_, i) => i % 2 === 1), (c, p) => {
      const reversed = buildPlan({ ...c.input, devices: [...c.input.devices].reverse() });
      return JSON.stringify(reversed) === JSON.stringify(p) ? null : 'plan depends on device order';
    });
  });

  test('actions are sorted, inside the horizon, with sane targets and durations', () => {
    check(list, (c, p) => {
      const now = parseIso(c.input.now);
      const end = now + c.input.horizonHours * 3_600_000;
      const ids = new Set<string>();
      let prev = -Infinity;
      for (const a of p.actions) {
        const t = parseIso(a.at);
        if (t < prev) return `actions not sorted at ${a.at}`;
        prev = t;
        if (t < now - MIN || t > end) return `action ${a.id} outside the horizon`;
        if (ids.has(a.id) && !(KNOWN_BUG.R14_outletThrash && a.kind === 'unplug')) return `duplicate id ${a.id}`;
        ids.add(a.id);
        if (a.kind === 'charge') {
          if (a.targetLevel === undefined || !(a.targetLevel > 0 && a.targetLevel <= 1)) return `target ${a.targetLevel}`;
          if (a.durationMin === undefined || !(a.durationMin >= 1) || !Number.isFinite(a.durationMin)) return `duration ${a.durationMin}`;
        }
      }
      return null;
    });
  });

  test('in a normal plan charging happens only while the schedule promises light', () => {
    check(list, (c, p) => {
      if (p.mode !== 'normal') return null;
      const runs = runsOf(c.input.days);
      const last = runs[runs.length - 1];
      const horizonEnd = parseIso(c.input.now) + c.input.horizonHours * 3_600_000;
      for (const a of p.actions.filter((x) => x.kind === 'charge')) {
        const start = parseIso(a.at);
        const run = runs.find((r) => r.start <= start && start < r.end);
        if (!run || !run.on) return `${a.deviceId} charges at ${a.at} without light`;
        // The last known run may go on after the data ends, so its duration is not bounded.
        const cutByHorizon = KNOWN_BUG.R15_horizonCut && run.start < horizonEnd && horizonEnd < run.end;
        if (run !== last && !cutByHorizon && start + (a.durationMin ?? 0) * MIN > run.end + MIN) return `${a.deviceId} charges past the end of light`;
      }
      return null;
    });
  });

  test('a device can only stop working while there is no light', () => {
    check(list, (c, p) => {
      if (p.mode !== 'normal') return null;
      const runs = runsOf(c.input.days);
      for (const f of p.forecasts) {
        if (f.runsUntil === null) continue;
        const t = parseIso(f.runsUntil);
        const run = runs.find((r) => r.start <= t && t <= r.end && !r.on);
        if (!run) return `${f.deviceId} stops at ${f.runsUntil} while there is light`;
      }
      return null;
    });
  });

  test('forecasts: one per device, inside the horizon, economy never worse than normal', () => {
    check(list, (c, p) => {
      const now = parseIso(c.input.now);
      const end = now + c.input.horizonHours * 3_600_000;
      if (p.forecasts.length !== c.input.devices.length) return 'forecast count';
      for (const f of p.forecasts) {
        if (f.runsUntil !== null) {
          const t = parseIso(f.runsUntil);
          if (t < now - MIN || t > end + MIN) return `${f.deviceId} runsUntil outside the horizon`;
          if (f.economyRunsUntil !== undefined && f.economyRunsUntil !== null && parseIso(f.economyRunsUntil) < t - MIN) {
            return `${f.deviceId} economy is worse than normal`;
          }
        }
        if (f.autonomyH !== null && !(f.autonomyH >= 0 && f.autonomyH <= 72)) return `${f.deviceId} autonomy ${f.autonomyH}`;
      }
      return null;
    });
  });

  test('energy does not appear from nothing: autonomy matches stored energy and load', () => {
    check(list, (c, p) => {
      const devices = byId(c.input.devices);
      const router = p.forecasts.find((f) => f.deviceId === 'router');
      if (!router || router.autonomyH === null) return 'router has no autonomy';
      const station = devices.get('station');
      const pb = devices.get('pb');
      if (pb) {
        // Power bank 74 Wh x level x 0.8 output efficiency, router 9 W is the only load.
        const expected = (74 * pb.level * 0.8) / 9;
        return Math.abs(router.autonomyH - expected) <= 0.05 ? null : `router autonomy ${router.autonomyH}, expected ${expected.toFixed(2)}`;
      }
      if (station && station.capacityWh === 512) {
        // Station 512 Wh x level x 0.85, loads router 12 W and laptop 18 W.
        const expected = (512 * station.level * 0.85) / 30;
        return Math.abs(router.autonomyH - expected) <= 0.05 ? null : `router autonomy ${router.autonomyH}, expected ${expected.toFixed(2)}`;
      }
      // Chain set: the router runs on the station first and then on the UPS, never longer than both together.
      const ups = devices.get('ups')!;
      const upper = ((station!.capacityWh! * station!.level + ups.capacityWh! * ups.level) * 0.85) / 14;
      return router.autonomyH <= upper + 0.05 ? null : `router autonomy ${router.autonomyH} above ${upper.toFixed(2)}`;
    });
  });

  test('devices without a battery are never charged', () => {
    check(list, (c, p) => {
      const devices = byId(c.input.devices);
      const bad = p.actions.find((a) => a.kind === 'charge' && devices.get(a.deviceId)?.capacityWh === null);
      return bad ? `charge for ${bad.deviceId}` : null;
    });
  });

  (KNOWN_BUG.R14_outletThrash ? test.skip : test)('the outlet limit is never exceeded', () => {
    check(list, (c, p) => {
      const limit = c.input.prefs.outletLimitW;
      if (limit === undefined) return null;
      const devices = byId(c.input.devices);
      const charges = p.actions.filter((a) => a.kind === 'charge');
      for (const a of charges) {
        const t = parseIso(a.at);
        let total = 0;
        for (const b of charges) {
          const s = parseIso(b.at);
          const e = s + (b.durationMin ?? 0) * MIN;
          // One minute of slack: durations are rounded to whole minutes.
          if (s <= t && t < e - MIN) total += Math.min(devices.get(b.deviceId)!.chargeInputW, limit);
        }
        if (total > limit) return `${total} W at ${a.at}`;
      }
      return null;
    });
  });

  test('every reason and warning key has a text in both languages and its parameters are filled in', () => {
    check(list, (_c, p) => {
      for (const a of p.actions) {
        const missing = missingText(a.reasonKey, a.reasonParams);
        if (missing) return missing;
        for (const [k, v] of Object.entries(a.reasonParams)) {
          if (typeof v === 'number' ? !Number.isFinite(v) : v === '') return `${a.reasonKey}.${k} is empty`;
          if (k === 'time' && !/^\d\d:\d\d$/.test(String(v))) return `${a.reasonKey}.time is ${v}`;
        }
      }
      for (const w of p.warnings) {
        const missingW = missingText(w.key, w.params);
        if (missingW) return missingW;
        for (const [k, v] of Object.entries(w.params)) {
          if (typeof v === 'number' && !Number.isFinite(v)) return `${w.key}.${k} is not a number`;
          if (k === 'time' && v !== '' && !/^\d\d:\d\d$/.test(String(v))) return `${w.key}.time is ${v}`;
        }
      }
      return null;
    });
  });

  test('during a scheduled outage nothing is charged before the light returns', () => {
    check(list, (c, p) => {
      if (c.input.powerNow !== 'off' || p.mode !== 'normal') return null;
      const now = parseIso(c.input.now);
      const current = runsOf(c.input.days).find((r) => r.start <= now && now < r.end)!;
      const early = p.actions.find((a) => a.kind === 'charge' && parseIso(a.at) < current.end);
      return early ? `${early.deviceId} charged at ${early.at} before ${new Date(current.end).toISOString()}` : null;
    });
  });
});

describe('48 hour horizon on every real schedule', () => {
  const list = SCHEDULE_SOURCES.flatMap((src) => cases(src, 48)).filter((_, i) => i % 3 === 0);

  test('properties hold across midnight: sorted, inside the horizon, charges only in light', () => {
    check(list, (c, p) => {
      const runs = runsOf(c.input.days);
      let prev = -Infinity;
      for (const a of p.actions) {
        const t = parseIso(a.at);
        if (t < prev) return 'not sorted';
        prev = t;
        if (p.mode === 'normal' && a.kind === 'charge') {
          const run = runs.find((r) => r.start <= t && t < r.end);
          if (!run || !run.on) return `${a.deviceId} charges at ${a.at} without light`;
        }
      }
      return null;
    });
  });
});

describe('Kyiv emergency status on every queue', () => {
  const list = sampleQueues(KYIV_EMERGENCY).flatMap((queue) =>
    (['on', 'off'] as const).map((powerNow) => {
      const now = at('12:00');
      return {
        label: `${queue} ${powerNow}`,
        input: {
          now,
          horizonHours: 24 as const,
          days: daysOf(KYIV_EMERGENCY, queue),
          powerNow,
          risk: 'elevated' as const,
          devices: DEVICE_SETS['station feeds router, phone, laptop'](now),
          prefs: { leadMinutes: 30 },
        },
      };
    }),
  );

  test('no light means emergency mode with no charging; light means charge everything to full now', () => {
    check(list, (c, p) => {
      if (c.input.powerNow === 'off') {
        if (p.mode !== 'emergency') return `mode ${p.mode}`;
        return p.actions.some((a) => a.kind === 'charge') ? 'charges during an emergency outage' : null;
      }
      if (p.mode !== 'economy') return `mode ${p.mode}`;
      for (const id of ['station', 'phone', 'laptop']) {
        const a = p.actions.find((x) => x.kind === 'charge' && x.deviceId === id);
        if (!a || a.at !== c.input.now || a.targetLevel !== 1) return `${id} is not charged to full now`;
      }
      return null;
    });
  });
});

describe('regressions of planner bugs these properties found (R14, R15, fixed)', () => {
  const kyiv = (queue: string) => SCHEDULE_SOURCES[0].days.filter((d) => d.queue === queue);

  test('R14: with a 500 W outlet the plan does not swap devices back and forth or repeat unplug', () => {
    const days = kyiv('1.1');
    const now = at('05:10');
    const p = buildPlan({
      now,
      horizonHours: 24,
      days,
      powerNow: scheduledPower(days, parseIso(now)),
      risk: 'low',
      devices: DEVICE_SETS['station, ups, router chain with outlet limit'](now),
      prefs: { leadMinutes: 30, outletLimitW: CHAIN_OUTLET_LIMIT_W },
    });
    const morning = p.actions.filter((a) => a.kind === 'unplug' && parseIso(a.at) < parseIso(at('07:30')));
    expect(morning.length).toBeLessThanOrEqual(1);
    expect(new Set(p.actions.map((a) => a.id)).size).toBe(p.actions.length);
  });

  test('R14: a charge interrupted by a device with a higher priority is split, and the unplug names it', () => {
    // Dnipro 1.1, light 10:30-16:00: the UPS and the laptop start at 10:30, the station (it feeds the router)
    // takes the 500 W socket at 10:50. Merged, the laptop charge covered the pause: 590 W on paper.
    const days = daysOf(SCHEDULE_SOURCES[1], '1.1');
    const now = at('05:10');
    const p = buildPlan({
      now,
      horizonHours: 24,
      days,
      powerNow: scheduledPower(days, parseIso(now)),
      risk: 'low',
      devices: DEVICE_SETS['station, ups, router chain with outlet limit'](now),
      prefs: { leadMinutes: 30, outletLimitW: CHAIN_OUTLET_LIMIT_W },
    });
    const short = (kind: string) =>
      p.actions
        .filter((a) => a.kind === kind && a.at.slice(11, 16) >= '10:30' && a.at.slice(11, 16) < '16:00')
        .map((a) => `${a.deviceId} ${a.at.slice(11, 16)}${a.durationMin ? ` ${a.durationMin}` : ''}`);
    expect(short('charge')).toEqual(['ups 10:30 17', 'laptop 10:30 20', 'station 10:50 11', 'laptop 11:05 33']);
    expect(short('unplug')).toEqual(['laptop 10:50', 'station 11:05']);
  });

  test('R15: a window cut by the horizon is not planned past the end of light the schedule shows', () => {
    const days = kyiv('16.1');
    const now = at('17:40');
    const p = buildPlan({
      now,
      horizonHours: 24,
      days,
      powerNow: scheduledPower(days, parseIso(now)),
      risk: 'low',
      devices: DEVICE_SETS['power bank feeds router, lamp'](now),
      prefs: { leadMinutes: 30 },
    });
    // Tomorrow 15:30-18:00 is light, the horizon ends at 17:40: at most 150 minutes are available.
    const last = p.actions.filter((a) => a.kind === 'charge' && a.deviceId === 'pb').pop()!;
    expect(last.at.slice(0, 16)).toBe('2026-12-03T15:30');
    expect(last.durationMin).toBeLessThanOrEqual(150);
  });
});

describe('regression of planner text gaps (R16, fixed)', () => {
  test('R16: every key sent with a day context has its _tomorrow or _later text in both languages', () => {
    const missing = new Set<string>();
    for (const src of SCHEDULE_SOURCES) {
      for (const c of cases(src, 48)) {
        const p = planOf(c);
        const items = [...p.actions.map((a) => [a.reasonKey, a.reasonParams] as const), ...p.warnings.map((w) => [w.key, w.params] as const)];
        for (const [key, params] of items) {
          if (typeof params.context !== 'string') continue;
          for (const [lang, tree] of Object.entries(LOCALES)) {
            if (!hasKey(tree, `${key}_${params.context}`)) missing.add(`${lang}: ${key}_${params.context}`);
          }
        }
      }
    }
    expect([...missing].sort()).toEqual([]);
  });
});
