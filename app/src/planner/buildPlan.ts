import type {
  Device,
  Plan,
  PlanAction,
  PlanForecast,
  PlanMode,
  PlannerInput,
  PlanWarning,
  Priority,
  ReasonParams,
} from '../domain/types';
import { PLANNER_CONFIG as C, etaOut } from './config';
import { overloadedDevices, runEngine, type EngineResult, type SimDevice } from './engine';
import { buildTimeline, getPowerStatus, type Segment } from './timeline';
import { fmtHm, fmtIso, HOUR_MS, kyivDate, MIN_MS, parseIso, whenParams } from './time';

function compareId(a: { id: string }, b: { id: string }): number {
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}

function clamp(x: number, lo: number, hi: number): number {
  return Math.min(hi, Math.max(lo, x));
}

function pct(x: number): number {
  return Math.round(clamp(x, 0, 1) * 100);
}

interface Prepared {
  /** Devices in simulation order: parents first, then by id. */
  sim: SimDevice[];
  source: Device[];
  /** Original priority of each device (the simulation uses the effective one). */
  ownPriority: Priority[];
  children: number[][];
  warnings: PlanWarning[];
}

function prepareDevices(devices: readonly Device[]): Prepared {
  const warnings: PlanWarning[] = [];
  const sorted = [...devices].sort(compareId);
  const byId = new Map(sorted.map((d) => [d.id, d]));
  const parentId = new Map<string, string | null>();
  for (const d of sorted) {
    const p = d.poweredBy ?? null;
    parentId.set(d.id, p && p !== d.id && byId.has(p) ? p : null);
  }
  for (const d of sorted) {
    let cur = parentId.get(d.id) ?? null;
    let steps = 0;
    while (cur !== null && steps <= sorted.length) {
      if (cur === d.id) {
        parentId.set(d.id, null);
        warnings.push({ key: 'plan.warning.powerCycle', params: { device: d.name } });
        break;
      }
      cur = parentId.get(cur) ?? null;
      steps++;
    }
  }
  const depth = (id: string): number => {
    let n = 0;
    let cur = parentId.get(id) ?? null;
    while (cur !== null) {
      n++;
      cur = parentId.get(cur) ?? null;
    }
    return n;
  };
  const ordered = [...sorted].sort((a, b) => depth(a.id) - depth(b.id) || compareId(a, b));
  const index = new Map(ordered.map((d, i) => [d.id, i]));
  const children: number[][] = ordered.map(() => []);
  const parentIndex = ordered.map((d) => {
    const p = parentId.get(d.id);
    return p ? (index.get(p) ?? -1) : -1;
  });
  parentIndex.forEach((p, i) => {
    if (p >= 0) children[p].push(i);
  });

  const ownPriority = ordered.map((d) => d.priority);
  const effective = [...ownPriority];
  for (let i = ordered.length - 1; i >= 0; i--) {
    const p = parentIndex[i];
    if (p >= 0 && effective[i] < effective[p]) effective[p] = effective[i];
  }

  const sim: SimDevice[] = ordered.map((d, i) => {
    const capScale = d.personal?.capacityScale ?? 1;
    const rateScale = d.personal?.chargeRateScale ?? 1;
    const capWh = d.capacityWh !== null && d.capacityWh > 0 ? d.capacityWh * capScale : null;
    return {
      id: d.id,
      kind: d.kind,
      priority: effective[i],
      capWh,
      energyWh: capWh === null ? 0 : clamp(d.level, 0, 1) * capWh,
      chargeInputW: Math.max(0, d.chargeInputW),
      chargeRateWh: Math.max(0, d.chargeInputW) * rateScale * C.etaCharge,
      drawW: Math.max(0, d.personal?.drawW ?? d.drawW ?? 0),
      maxOutW: d.outputW !== undefined && d.outputW > 0 ? d.outputW : null,
      parent: parentIndex[i],
    };
  });
  return { sim, source: ordered, ownPriority, children, warnings };
}

function allOn(from: number, to: number): Segment[] {
  return [{ start: from, end: to, on: true, hasMaybe: false, allMaybe: false, openEnd: true }];
}

function allOff(from: number, to: number): Segment[] {
  return [{ start: from, end: to, on: false, hasMaybe: false, allMaybe: false, openEnd: true }];
}

/**
 * The light is on although the slot says "maybe": the light is confirmed until the end of that slot,
 * and the rest of the schedule stays as it is.
 */
function liftMaybe(segments: Segment[], now: number, until: number | null): Segment[] {
  const first = segments[0];
  const cut = Math.min(until ?? first.end, first.end);
  const lifted: Segment = { start: now, end: cut, on: true, hasMaybe: true, allMaybe: false, openEnd: cut === first.end && first.openEnd, ...(cut === first.end && first.fullEnd !== undefined ? { fullEnd: first.fullEnd } : {}) };
  const rest: Segment[] = [];
  if (cut < first.end) rest.push({ ...first, start: cut });
  rest.push(...segments.slice(1));
  const merged: Segment[] = [];
  for (const s of [lifted, ...rest]) {
    const last = merged[merged.length - 1];
    if (last && last.on && s.on && last.end === s.start) {
      last.end = s.end;
      last.openEnd = s.openEnd;
      last.hasMaybe = last.hasMaybe || s.hasMaybe;
    } else {
      merged.push({ ...s });
    }
  }
  return merged;
}

function copyWithEnergy(sim: readonly SimDevice[], energies: readonly number[]): SimDevice[] {
  return sim.map((d, i) => ({ ...d, energyWh: energies[i] }));
}

export function buildPlan(input: PlannerInput): Plan {
  const now = parseIso(input.now);
  const horizonEnd = now + input.horizonHours * HOUR_MS;
  const prepared = prepareDevices(input.devices);
  const { sim, source, ownPriority, children } = prepared;
  const warnings: PlanWarning[] = [...prepared.warnings];
  const n = sim.length;
  const none: ReadonlySet<string> = new Set<string>();

  const todayDate = kyivDate(now);
  const todayDays = input.days.filter((d) => d.date === todayDate);
  const emergencyStatus = todayDays.some((d) => d.status === 'emergency') && !todayDays.some((d) => d.status === 'schedule');
  // A limit of 0 or less means nothing was entered, not "no socket".
  const outletLimit = input.prefs.outletLimitW !== undefined && input.prefs.outletLimitW > 0 ? input.prefs.outletLimitW : undefined;
  let scheduled = buildTimeline(input.days, now, horizonEnd, 24 * HOUR_MS);
  if (input.powerNow === 'on' && scheduled.length > 0 && !scheduled[0].on) {
    const status = getPowerStatus(input.days, now);
    if (status.state === 'maybe') scheduled = liftMaybe(scheduled, now, status.until);
  }
  const schedState: 'on' | 'off' | 'none' = scheduled.length === 0 ? 'none' : scheduled[0].on ? 'on' : 'off';

  let mode: PlanMode;
  let segments: Segment[];
  // Why the plan is in economy, said in the reason of every charge (the actual cause, not always "no schedule").
  let economyReason = 'plan.reason.unknownSchedule';
  if (input.powerNow === 'off' && (schedState !== 'off' || input.outageConfirmed === true)) {
    mode = 'emergency';
    segments = allOff(now, horizonEnd);
  } else if (input.powerNow === 'unknown' && input.outageConfirmed === true && schedState !== 'off') {
    mode = 'emergency';
    segments = allOff(now, horizonEnd);
  } else if (emergencyStatus) {
    // The operator suspended the schedule ("екстрені відключення"). There is a schedule, it just does not apply,
    // and the screen already says so in its banner: no "no schedule" warning here.
    mode = 'economy';
    segments = allOn(now, horizonEnd);
    economyReason = 'plan.reason.emergencyStatus';
  } else if (schedState === 'none') {
    mode = 'economy';
    segments = allOn(now, horizonEnd);
    warnings.push({ key: 'plan.warning.noSchedule', params: {} });
  } else if (input.powerNow === 'on' && schedState === 'off') {
    mode = 'economy';
    segments = allOn(now, horizonEnd);
    economyReason = 'plan.reason.scheduleMismatch';
    warnings.push({ key: 'plan.warning.scheduleMismatch', params: {} });
  } else if (input.risk === 'high' && schedState === 'on') {
    mode = 'economy';
    segments = scheduled;
  } else {
    mode = 'normal';
    segments = scheduled;
  }
  if (mode !== 'emergency' && segments.length > 0 && segments[segments.length - 1].end < horizonEnd - MIN_MS && schedState !== 'none') {
    const end = segments[segments.length - 1].end;
    const when = whenParams(end - MIN_MS, now);
    warnings.push({
      key: 'plan.warning.horizonShort',
      params: { until: fmtHm(end) === '00:00' ? '24:00' : fmtHm(end), ...(when.context ? { context: when.context } : {}) },
    });
  }

  // Roll stale levels forward with the schedule (drain only, no charging that was never seen).
  // Every device is rolled from the same snapshot, so the result does not depend on the device order.
  const snapshot = sim.map((x) => x.energyWh);
  for (let i = 0; i < n; i++) {
    const d = source[i];
    if (sim[i].capWh === null) continue;
    const levelAt = parseIso(d.levelAt);
    if (now - levelAt <= C.staleLevelMs) continue;
    const past = buildTimeline(input.days, levelAt, now);
    if (past.length > 0) {
      const result = runEngine({
        devices: copyWithEnergy(sim, snapshot),
        segments: past,
        charge: false,
        targetLevel: () => 0,
        shed: none,
      });
      sim[i] = { ...sim[i], energyWh: result.energyWh[i] };
    }
    if (now - levelAt >= HOUR_MS) {
      warnings.push({ key: 'plan.warning.staleLevel', params: { device: d.name, hours: Math.round((now - levelAt) / HOUR_MS) } });
    }
  }

  const drainW = (i: number): number => {
    const walk = (k: number): number => sim[k].drawW + children[k].reduce((sum, c) => sum + walk(c), 0);
    return walk(i) / etaOut(sim[i].kind);
  };
  const drain = sim.map((_, i) => drainW(i));

  const targetLevel = (i: number, si: number): number => {
    if (mode === 'economy') return 1;
    const base = sim[i].priority <= 2 ? C.baseTargetCritical : C.baseTargetOther;
    const next = segments[si + 1];
    if (!next || next.on) return base;
    if (next.openEnd && next.fullEnd === undefined) return 1;
    const cap = sim[i].capWh ?? 1;
    const need = (drain[i] * ((next.fullEnd ?? next.end) - next.start)) / HOUR_MS;
    return Math.min(1, Math.max(base, C.reserve[input.risk] + need / cap));
  };

  const main = runEngine({
    devices: sim,
    segments,
    outletLimitW: outletLimit,
    charge: true,
    targetLevel,
    shed: none,
  });

  const actions: PlanAction[] = [];
  const firstDependent = (i: number): number => {
    const stack = [...children[i]];
    while (stack.length > 0) {
      const k = stack.shift() as number;
      if (ownPriority[k] <= 2) return k;
      stack.push(...children[k]);
    }
    return -1;
  };

  for (const rec of main.charges) {
    if (rec.minutes < C.minChargeMin) continue;
    const i = rec.deviceIndex;
    const cap = sim[i].capWh ?? 1;
    const next = segments[rec.segmentIndex + 1];
    const offStart = next && !next.on ? next.start : null;
    const startLevel = rec.startEnergyWh / cap;
    let reasonKey: string;
    let reasonParams: ReasonParams;
    const dependent = firstDependent(i);
    if (mode === 'economy') {
      reasonKey = input.risk === 'high' ? 'plan.reason.highRisk' : economyReason;
      reasonParams = {};
    } else if (dependent >= 0 && offStart !== null) {
      reasonKey = 'plan.reason.feedsDevice';
      reasonParams = { device: source[dependent].name, ...whenParams(offStart, now) };
    } else if (offStart !== null && startLevel < 0.2) {
      reasonKey = 'plan.reason.lowLevel';
      reasonParams = { level: pct(startLevel), ...whenParams(offStart, now) };
    } else if (offStart !== null) {
      reasonKey = 'plan.reason.nextOffWindow';
      reasonParams = { ...whenParams(offStart, now) };
    } else {
      reasonKey = 'plan.reason.baseline';
      reasonParams = {};
    }
    // A window cut by the end of the known data goes on: report the real goal and the time it takes.
    // Only a charge that was still running when the data ended goes on; one that gave the socket away
    // earlier stays as it was, otherwise it would overlap the charge that took its place (R14).
    let reached = rec.endEnergyWh / cap;
    let minutes = rec.minutes;
    const goal = targetLevel(i, rec.segmentIndex);
    const seg = segments[rec.segmentIndex];
    const runsToEnd = seg.end - rec.end < 1000;
    if (seg.openEnd && runsToEnd && rec.endEnergyWh < cap * goal - 1e-6 && sim[i].chargeRateWh > 0) {
      const needMin = ((goal * cap - rec.startEnergyWh) / sim[i].chargeRateWh) * 60;
      const availableMin = seg.fullEnd !== undefined ? (seg.fullEnd - rec.start) / MIN_MS : Number.POSITIVE_INFINITY;
      if (needMin <= availableMin) {
        reached = goal;
        minutes = needMin;
      } else {
        minutes = availableMin;
        reached = (rec.startEnergyWh + (sim[i].chargeRateWh * availableMin) / 60) / cap;
        warnings.push({
          key: 'plan.warning.partialCharge',
          params: { device: source[i].name, level: pct(reached), ...whenParams(seg.fullEnd as number, now) },
        });
      }
    }
    actions.push({
      id: `charge:${sim[i].id}:${fmtIso(rec.start)}`,
      at: fmtIso(rec.start),
      kind: 'charge',
      deviceId: sim[i].id,
      targetLevel: Math.round(reached * 100) / 100,
      durationMin: Math.max(1, Math.round(minutes)),
      reasonKey,
      reasonParams,
    });
  }

  const seenUnplug = new Set<string>();
  for (const u of main.unplugs) {
    const id = `unplug:${sim[u.deviceIndex].id}:${fmtIso(u.at)}`;
    if (seenUnplug.has(id)) continue;
    seenUnplug.add(id);
    actions.push({
      id,
      at: fmtIso(u.at),
      kind: 'unplug',
      deviceId: sim[u.deviceIndex].id,
      reasonKey: 'plan.reason.outletBusy',
      reasonParams: { device: source[u.forIndex].name },
    });
  }

  for (const p of main.partials) {
    const next = segments[p.segmentIndex + 1];
    warnings.push({
      key: 'plan.warning.partialCharge',
      params: {
        device: source[p.deviceIndex].name,
        level: pct(p.level),
        ...(next && !next.on ? whenParams(next.start, now) : { time: '' }),
      },
    });
  }

  // Devices that lose power in the horizon. A device without any backup dies at every outage by design.
  const noBackup = (i: number): boolean => sim[i].capWh === null && sim[i].parent < 0;
  for (let i = 0; i < n; i++) {
    if (main.demand[i] && noBackup(i) && main.deadAt.has(i)) {
      warnings.push({ key: 'plan.warning.noBackup', params: { device: source[i].name } });
    }
  }
  for (const o of overloadedDevices(sim, none)) {
    warnings.push({
      key: 'plan.warning.overload',
      params: { device: source[o.deviceIndex].name, loadW: Math.round(o.loadW), outputW: Math.round(o.outputW) },
    });
  }
  const critical: number[] = [];
  for (let i = 0; i < n; i++) {
    // Only devices that draw power themselves get a warning; a station that merely feeds the router does not repeat it.
    if (ownPriority[i] <= 2 && sim[i].drawW > 0 && main.deadAt.has(i) && !noBackup(i)) critical.push(i);
  }
  critical.sort((a, b) => ownPriority[a] - ownPriority[b] || (main.deadAt.get(a) ?? 0) - (main.deadAt.get(b) ?? 0) || a - b);

  // Economy: switch off low priority loads that are fed from a battery, if that keeps the important ones alive longer.
  let economy: EngineResult | null = null;
  if (critical.length > 0) {
    const shedIds = new Set<string>();
    for (let i = 0; i < n; i++) {
      if (ownPriority[i] >= 3 && sim[i].parent >= 0 && sim[i].drawW > 0) shedIds.add(sim[i].id);
    }
    if (shedIds.size > 0) {
      const attempt = runEngine({
        devices: sim,
        segments,
        outletLimitW: outletLimit,
        charge: true,
        targetLevel,
        shed: shedIds,
      });
      // An outage window gets its own action when a critical device dies in it and switching off helps there.
      let improved = false;
      segments.forEach((seg, si) => {
        if (seg.on || seg.end <= now) return;
        const dying = critical.filter((c) => main.deadBySegment.has(`${si}:${c}`));
        if (dying.length === 0) return;
        const helped = dying.filter((c) => {
          const after = attempt.deadBySegment.get(`${si}:${c}`);
          return after === undefined || after > (main.deadBySegment.get(`${si}:${c}`) ?? 0) + 5 * MIN_MS;
        });
        if (helped.length === 0) return;
        improved = true;
        const focus = helped[0];
        const newDeath = attempt.deadBySegment.get(`${si}:${focus}`);
        const at = Math.max(now, seg.start);
        for (const id of [...shedIds].sort()) {
          actions.push({
            id: `economy:${id}:${fmtIso(at)}`,
            at: fmtIso(at),
            kind: 'switch_to_economy',
            deviceId: id,
            reasonKey: newDeath === undefined ? 'plan.reason.economyKeeps' : 'plan.reason.economyExtends',
            reasonParams:
              newDeath === undefined
                ? { protected: source[focus].name }
                : { protected: source[focus].name, ...whenParams(newDeath, now) },
          });
        }
      });
      if (improved) economy = attempt;
    }
  }  const finalDeaths = economy ?? main;
  for (const c of critical) {
    const death = finalDeaths.deadAt.get(c);
    if (death !== undefined) {
      warnings.push({ key: 'plan.warning.willNotLast', params: { device: source[c].name, ...whenParams(death, now) } });
    }
  }

  // Autonomy from the current level, with no mains at all.
  const autonomy = runEngine({
    devices: sim,
    segments: allOff(now, now + C.autonomyCapH * HOUR_MS),
    charge: false,
    targetLevel: () => 0,
    shed: none,
  });

  const forecasts: PlanForecast[] = sim.map((s, i) => {
    const idle = !main.demand[i];
    const death = main.deadAt.get(i);
    const forecast: PlanForecast = {
      deviceId: s.id,
      priority: ownPriority[i],
      idle,
      runsUntil: idle || death === undefined ? null : fmtIso(death),
      autonomyH: null,
    };
    if (!autonomy.demand[i]) {
      forecast.autonomyH = null;
    } else {
      const dead = autonomy.deadAt.get(i);
      forecast.autonomyH = dead === undefined ? C.autonomyCapH : Math.round(Math.max(0, (dead - now) / HOUR_MS) * 100) / 100;
    }
    if (economy && !idle) {
      const ed = economy.deadAt.get(i);
      forecast.economyRunsUntil = ed === undefined ? null : fmtIso(ed);
    }
    return forecast;
  });
  forecasts.sort((a, b) => a.priority - b.priority || (a.deviceId < b.deviceId ? -1 : 1));

  const priorityOf = new Map(sim.map((s) => [s.id, s.priority]));
  actions.sort((a, b) => {
    if (a.at !== b.at) return a.at < b.at ? -1 : 1;
    const pa = priorityOf.get(a.deviceId) ?? 4;
    const pb = priorityOf.get(b.deviceId) ?? 4;
    if (pa !== pb) return pa - pb;
    return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
  });

  return {
    generatedAt: fmtIso(now),
    horizonHours: input.horizonHours,
    mode,
    actions,
    forecasts,
    warnings,
  };
}
