import type { DeviceKind, Priority } from '../domain/types';
import { PLANNER_CONFIG as C, etaOut } from './config';
import type { Segment } from './timeline';
import { HOUR_MS, MIN_MS } from './time';

/** A device prepared for simulation. The array must list every parent before its children. */
export interface SimDevice {
  id: string;
  kind: DeviceKind;
  priority: Priority;
  /** Capacity in Wh, null when the device has no battery. */
  capWh: number | null;
  energyWh: number;
  /** Power taken from the socket while charging, W. */
  chargeInputW: number;
  /** Energy that reaches the battery per hour at full input power, Wh/h. */
  chargeRateWh: number;
  drawW: number;
  /** Maximum power the device can give to others, W, or null when unknown. */
  maxOutW: number | null;
  /** Index of the device that powers this one without mains, or -1. */
  parent: number;
}

export interface ChargeRecord {
  deviceIndex: number;
  segmentIndex: number;
  start: number;
  end: number;
  minutes: number;
  startEnergyWh: number;
  endEnergyWh: number;
}

export interface UnplugRecord {
  /** The device that has finished charging. */
  deviceIndex: number;
  /** The device that was waiting for the socket. */
  forIndex: number;
  at: number;
}

export interface PartialRecord {
  deviceIndex: number;
  segmentIndex: number;
  level: number;
  target: number;
}

/** Devices whose connected loads together draw more than the device can give. */
export function overloadedDevices(
  devices: readonly SimDevice[],
  shed: ReadonlySet<string>,
): { deviceIndex: number; loadW: number; outputW: number }[] {
  const draw = devices.map((d) => (shed.has(d.id) ? 0 : d.drawW));
  const below = new Array<number>(devices.length).fill(0);
  for (let i = devices.length - 1; i >= 0; i--) {
    const parent = devices[i].parent;
    if (parent >= 0) below[parent] += draw[i] + below[i];
  }
  const result: { deviceIndex: number; loadW: number; outputW: number }[] = [];
  devices.forEach((d, i) => {
    if (d.maxOutW !== null && d.maxOutW > 0 && below[i] > d.maxOutW + 1e-9) {
      result.push({ deviceIndex: i, loadW: below[i], outputW: d.maxOutW });
    }
  });
  return result;
}

export interface EngineOptions {
  devices: readonly SimDevice[];
  segments: readonly Segment[];
  outletLimitW?: number;
  charge: boolean;
  /** Target level (0..1) for a device in the given on-segment. */
  targetLevel: (deviceIndex: number, segmentIndex: number) => number;
  /** Devices switched off from the start (economy). */
  shed: ReadonlySet<string>;
}

export interface EngineResult {
  /** First time each device with demand lost power. */
  deadAt: Map<number, number>;
  /** The same per outage window, keyed "segmentIndex:deviceIndex". */
  deadBySegment: Map<string, number>;
  charges: ChargeRecord[];
  unplugs: UnplugRecord[];
  partials: PartialRecord[];
  energyWh: number[];
  /** Which devices have something to supply (own draw or a loaded child). */
  demand: boolean[];
}

export function runEngine(opts: EngineOptions): EngineResult {
  const devs = opts.devices;
  const n = devs.length;
  const energy = devs.map((d) => d.energyWh);
  const shed = devs.map((d) => opts.shed.has(d.id));
  const draw = devs.map((d, i) => (shed[i] ? 0 : d.drawW));
  const demand = draw.map((w) => w > 0);
  for (let i = n - 1; i >= 0; i--) {
    const parent = devs[i].parent;
    if (parent >= 0 && demand[i]) demand[parent] = true;
  }

  const overloaded = new Array<boolean>(n).fill(false);
  for (const o of overloadedDevices(devs, opts.shed)) overloaded[o.deviceIndex] = true;

  const deadAt = new Map<number, number>();
  const deadBySegment = new Map<string, number>();
  let currentSegment = 0;
  const exhaustAt = new Map<number, number>();
  const charges = new Map<string, ChargeRecord>();
  const unplugs: UnplugRecord[] = [];
  const partials: PartialRecord[] = [];
  let prevPayer: number[] = new Array<number>(n).fill(-1);

  function evalPower(): { has: boolean[]; payer: number[]; pass: number[] } {
    const has = new Array<boolean>(n).fill(false);
    const payer = new Array<number>(n).fill(-1);
    // Product of the efficiencies of the devices a load passes through before it reaches its battery.
    const pass = new Array<number>(n).fill(1);
    for (let i = 0; i < n; i++) {
      const parent = devs[i].parent;
      if (parent >= 0 && has[parent] && devs[parent].capWh !== null && !overloaded[parent]) {
        has[i] = true;
        payer[i] = payer[parent];
        pass[i] = pass[parent] * (payer[parent] === parent ? 1 : etaOut(devs[parent].kind));
      } else if (devs[i].capWh !== null && energy[i] > C.epsWh) {
        has[i] = true;
        payer[i] = i;
      }
    }
    return { has, payer, pass };
  }

  function markDeaths(t: number, has: boolean[]): void {
    for (let i = 0; i < n; i++) {
      if (!demand[i] || has[i]) continue;
      const key = `${currentSegment}:${i}`;
      if (deadBySegment.has(key)) continue;
      const before = prevPayer[i];
      const exhausted = before >= 0 ? exhaustAt.get(before) : undefined;
      const when = exhausted !== undefined && exhausted <= t && exhausted >= t - 2 * C.stepMs ? exhausted : t;
      deadBySegment.set(key, when);
      if (!deadAt.has(i)) deadAt.set(i, when);
    }
  }

  function offStep(t: number, dt: number): void {
    const { has, payer, pass } = evalPower();
    markDeaths(t, has);
    const load = new Array<number>(n).fill(0);
    for (let i = 0; i < n; i++) {
      if (has[i]) load[payer[i]] += draw[i] / pass[i];
    }
    const dtH = dt / HOUR_MS;
    for (let i = 0; i < n; i++) {
      if (load[i] <= 0) continue;
      const rate = load[i] / etaOut(devs[i].kind);
      const used = rate * dtH;
      if (used >= energy[i] - C.epsWh) {
        exhaustAt.set(i, t + (energy[i] / rate) * HOUR_MS);
        energy[i] = 0;
      } else {
        energy[i] -= used;
      }
    }
    prevPayer = payer;
  }

  let waiting = new Set<number>();
  let prevCharging = new Set<number>();
  /** Key of the charge record each device is adding to in the current on-segment. */
  let runKey = new Map<number, string>();

  function onStep(t: number, dt: number, si: number): void {
    if (!opts.charge) return;
    const dtH = dt / HOUR_MS;
    const limit = opts.outletLimitW ?? Number.POSITIVE_INFINITY;
    let remaining = limit;
    const candidates: number[] = [];
    for (let i = 0; i < n; i++) {
      const d = devs[i];
      if (d.capWh === null || d.chargeInputW <= 0) continue;
      if (energy[i] < d.capWh * opts.targetLevel(i, si) - C.epsWh) candidates.push(i);
    }
    candidates.sort((a, b) => {
      const da = devs[a];
      const db = devs[b];
      if (da.priority !== db.priority) return da.priority - db.priority;
      // A device that is already charging keeps the socket until it is done; without this two devices of the
      // same priority swap every step, because the one that has just charged is no longer the emptiest.
      const stickyA = prevCharging.has(a) ? 0 : 1;
      const stickyB = prevCharging.has(b) ? 0 : 1;
      if (stickyA !== stickyB) return stickyA - stickyB;
      const la = energy[a] / (da.capWh ?? 1);
      const lb = energy[b] / (db.capWh ?? 1);
      if (la !== lb) return la - lb;
      return da.id < db.id ? -1 : da.id > db.id ? 1 : 0;
    });
    const chargingNow = new Set<number>();
    for (const i of candidates) {
      const d = devs[i];
      const cap = d.capWh ?? 0;
      const power = Math.min(d.chargeInputW, limit);
      if (power > remaining + 1e-9) {
        waiting.add(i);
        continue;
      }
      const targetEnergy = cap * opts.targetLevel(i, si);
      const startEnergy = energy[i];
      const fullStepGain = d.chargeRateWh * (power / d.chargeInputW) * dtH;
      energy[i] = Math.min(targetEnergy, energy[i] + fullStepGain);
      // The last step of a charge is usually partial: count only the time it really took.
      const used = fullStepGain > 0 ? dt * ((energy[i] - startEnergy) / fullStepGain) : dt;
      remaining -= power;
      chargingNow.add(i);
      // A charge that was interrupted (a device with a higher priority took the socket) starts a new record
      // when it resumes. Merged into one, it would cover the pause and overlap the other charge in the plan,
      // so together they would look like more than the outlet limit (R14).
      let key = runKey.get(i);
      if (key === undefined || !prevCharging.has(i)) {
        key = `${si}:${i}:${t}`;
        runKey.set(i, key);
      }
      const record = charges.get(key);
      if (record) {
        record.end = t + used;
        record.minutes += used / MIN_MS;
        record.endEnergyWh = energy[i];
      } else {
        charges.set(key, {
          deviceIndex: i,
          segmentIndex: si,
          start: t,
          end: t + used,
          minutes: used / MIN_MS,
          startEnergyWh: startEnergy,
          endEnergyWh: energy[i],
        });
      }
    }
    for (const i of chargingNow) {
      if (!prevCharging.has(i) && waiting.has(i)) {
        // Name the device that really has to give up the socket: one that still needs charge. A device that
        // has just reached its target is named only when nobody was pushed out.
        let pick = -1;
        for (const j of prevCharging) {
          if (chargingNow.has(j)) continue;
          const dj = devs[j];
          const stillNeeds = dj.capWh !== null && energy[j] < dj.capWh * opts.targetLevel(j, si) - C.epsWh;
          if (stillNeeds) {
            pick = j;
            break;
          }
          if (pick < 0) pick = j;
        }
        if (pick >= 0) unplugs.push({ deviceIndex: pick, forIndex: i, at: t });
      }
      waiting.delete(i);
    }
    prevCharging = chargingNow;
  }

  for (let si = 0; si < opts.segments.length; si++) {
    const seg = opts.segments[si];
    currentSegment = si;
    prevCharging = new Set<number>();
    waiting = new Set<number>();
    runKey = new Map<number, string>();
    let t = seg.start;
    while (seg.end - t > 1) {
      const dt = Math.min(C.stepMs, seg.end - t);
      if (seg.on) onStep(t, dt, si);
      else offStep(t, dt);
      t += dt;
    }
    if (!seg.on) {
      const { has } = evalPower();
      markDeaths(seg.end, has);
    } else if (opts.charge && !seg.openEnd) {
      for (let i = 0; i < n; i++) {
        const d = devs[i];
        if (d.capWh === null || d.chargeInputW <= 0) continue;
        const target = opts.targetLevel(i, si);
        if (energy[i] < d.capWh * (target - C.partialTolerance) - C.epsWh) {
          partials.push({ deviceIndex: i, segmentIndex: si, level: energy[i] / d.capWh, target });
        }
      }
    }
  }

  return {
    deadAt,
    deadBySegment,
    charges: [...charges.values()],
    unplugs,
    partials,
    energyWh: energy,
    demand,
  };
}
