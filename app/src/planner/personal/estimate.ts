import type { Device, PersonalEstimates } from '../../domain/types';
import { etaOut, PLANNER_CONFIG as C } from '../config';
import { HOUR_MS, parseIso } from '../time';

/**
 * One observation of a device, kept on the phone and never sent anywhere.
 * "It was 80 %, after 5 hours with the router it was 35 %" is a discharge sample.
 */
export interface EnergySample {
  deviceId: string;
  kind: 'discharge' | 'charge';
  fromAt: string;
  toAt: string;
  fromLevel: number;
  toLevel: number;
  /**
   * Discharge: the catalog draw in watts of everything that ran from this device in the interval
   * (its own draw plus the loads it powered), as the planner assumed it.
   * Not used for charge samples.
   */
  loadW?: number;
  /** Charge: the power of the charger used, if it differs from `Device.chargeInputW`. */
  inputW?: number;
  /** Error of one level reading, as a share (0.02 for a digital display, about 0.1 for LED segments). */
  levelError?: number;
}

export const PERSONAL_CONFIG = {
  /** Prior spread of the runtime scale in log space: the catalog is usually right within about 25 %. */
  priorSigmaRuntime: 0.25,
  priorSigmaCharge: 0.3,
  /** Load changes from hour to hour; this is the part of the error that more readings cannot remove. */
  modelNoise: 0.08,
  /** An observation loses half of its weight every this many days (batteries age, habits change). */
  halfLifeDays: 120,
  minDurationH: 0.25,
  minDischargeDrop: 0.1,
  minChargeGain: 0.08,
  /** Charging above this level slows down, such samples count less. */
  taperLevel: 0.85,
  taperWeight: 0.3,
  defaultLevelError: 0.05,
  scaleMin: 0.3,
  scaleMax: 1.5,
  rateMin: 0.2,
  rateMax: 1.5,
} as const;

export type RejectReason =
  | 'wrong_device'
  | 'bad_time'
  | 'too_short'
  | 'bad_level'
  | 'small_change'
  | 'no_load'
  | 'no_charger'
  | 'no_battery'
  | 'already_full';

/** Why a sample is not used, or null if it is fine. A sample that does not fit is simply ignored. */
export function rejectReason(device: Device, sample: EnergySample): RejectReason | null {
  const cfg = PERSONAL_CONFIG;
  if (sample.deviceId !== device.id) return 'wrong_device';
  if (device.capacityWh === null || device.capacityWh <= 0) return 'no_battery';
  const from = Date.parse(sample.fromAt);
  const to = Date.parse(sample.toAt);
  if (Number.isNaN(from) || Number.isNaN(to) || to <= from) return 'bad_time';
  if ((to - from) / HOUR_MS < cfg.minDurationH) return 'too_short';
  const levels = [sample.fromLevel, sample.toLevel];
  if (levels.some((x) => !Number.isFinite(x) || x < 0 || x > 1)) return 'bad_level';
  if (sample.kind === 'discharge') {
    if (sample.fromLevel - sample.toLevel < cfg.minDischargeDrop) return 'small_change';
    if (!sample.loadW || sample.loadW <= 0) return 'no_load';
  } else {
    if (sample.toLevel - sample.fromLevel < cfg.minChargeGain) return 'small_change';
    if (sample.fromLevel >= cfg.taperLevel) return 'already_full';
    if ((sample.inputW ?? device.chargeInputW) <= 0) return 'no_charger';
  }
  return null;
}

interface Observation {
  value: number;
  variance: number;
  weight: number;
}

function ageWeight(sample: EnergySample, now: number): number {
  const ageDays = Math.max(0, (now - Date.parse(sample.toAt)) / (24 * HOUR_MS));
  return Math.pow(0.5, ageDays / PERSONAL_CONFIG.halfLifeDays);
}

function relativeVariance(change: number, sample: EnergySample): number {
  const e = sample.levelError ?? PERSONAL_CONFIG.defaultLevelError;
  const readingError = (Math.SQRT2 * e) / change;
  return readingError * readingError + PERSONAL_CONFIG.modelNoise * PERSONAL_CONFIG.modelNoise;
}

/**
 * Posterior of a log-scale parameter: a normal prior at 0 and normal observations, with a few rounds
 * of Cauchy-style re-weighting so that one odd reading (a forgotten charger, a typo) cannot drag the estimate.
 */
function posterior(observations: Observation[], priorSigma: number): { mean: number; sigma: number } {
  const priorPrecision = 1 / (priorSigma * priorSigma);
  const solve = (factors: number[]): { mean: number; precision: number } => {
    let precision = priorPrecision;
    let sum = 0;
    observations.forEach((o, i) => {
      const w = (o.weight * factors[i]) / o.variance;
      precision += w;
      sum += w * o.value;
    });
    return { mean: sum / precision, precision };
  };
  let factors = observations.map(() => 1);
  let result = solve(factors);
  for (let round = 0; round < 3; round++) {
    factors = observations.map((o) => {
      const z = (o.value - result.mean) / (2.5 * Math.sqrt(o.variance));
      return 1 / (1 + z * z);
    });
    result = solve(factors);
  }
  return { mean: result.mean, sigma: Math.sqrt(1 / result.precision) };
}

/**
 * Personal estimates of one device from its history. A pure function of the device and the samples:
 * the same history always gives the same numbers, and it runs on the phone without any server.
 *
 * What is estimated, and what is not. From "level dropped from 80 to 35 % in 5 hours with these loads"
 * the capacity and the real draw cannot be told apart, but the planner only needs their ratio
 * (how long the device lasts). That ratio is reported as `capacityScale`. Charging gives the ratio of
 * capacity to charging speed, reported as `chargeRateScale` relative to the current `capacityScale`.
 */
export function estimatePersonal(device: Device, samples: readonly EnergySample[], now: number | string): PersonalEstimates {
  const cfg = PERSONAL_CONFIG;
  const nowMs = typeof now === 'string' ? parseIso(now) : now;
  const cap = device.capacityWh ?? 0;
  const mine = samples
    .filter((s) => rejectReason(device, s) === null)
    .sort((a, b) => (a.toAt < b.toAt ? -1 : a.toAt > b.toAt ? 1 : a.fromAt < b.fromAt ? -1 : 1));

  const discharge: Observation[] = [];
  for (const s of mine.filter((x) => x.kind === 'discharge')) {
    const drop = s.fromLevel - s.toLevel;
    const hours = (Date.parse(s.toAt) - Date.parse(s.fromAt)) / HOUR_MS;
    const predictedHours = (drop * cap) / ((s.loadW as number) / etaOut(device.kind));
    discharge.push({ value: Math.log(hours / predictedHours), variance: relativeVariance(drop, s), weight: ageWeight(s, nowMs) });
  }
  const runtime = posterior(discharge, cfg.priorSigmaRuntime);
  const capacityScale = Math.min(cfg.scaleMax, Math.max(cfg.scaleMin, Math.exp(runtime.mean)));

  const charge: Observation[] = [];
  for (const s of mine.filter((x) => x.kind === 'charge')) {
    const gain = s.toLevel - s.fromLevel;
    const hours = (Date.parse(s.toAt) - Date.parse(s.fromAt)) / HOUR_MS;
    const power = s.inputW ?? device.chargeInputW;
    const observedRate = gain / hours;
    const scale = (observedRate * cap * capacityScale) / (power * C.etaCharge);
    const taper = s.toLevel > cfg.taperLevel ? cfg.taperWeight : 1;
    if (scale > 0) charge.push({ value: Math.log(scale), variance: relativeVariance(gain, s), weight: ageWeight(s, nowMs) * taper });
  }
  const rate = posterior(charge, cfg.priorSigmaCharge);
  const chargeRateScale = Math.min(cfg.rateMax, Math.max(cfg.rateMin, Math.exp(rate.mean)));

  return {
    capacityScale: round3(capacityScale),
    chargeRateScale: round3(chargeRateScale),
    // Relative error of the run time forecast (0.12 means plus or minus 12 percent).
    sigma: round3(runtime.sigma),
    n: discharge.length + charge.length,
  };
}

function round3(x: number): number {
  return Math.round(x * 1000) / 1000;
}

/** Attaches personal estimates to every device that has accepted samples. Devices without any stay as they are. */
export function withPersonalEstimates(
  devices: readonly Device[],
  samples: readonly EnergySample[],
  now: number | string,
): Device[] {
  return devices.map((device) => {
    const own = samples.filter((s) => s.deviceId === device.id);
    if (own.length === 0) return device;
    const personal = estimatePersonal(device, own, now);
    return personal.n === 0 ? device : { ...device, personal };
  });
}

/** Forecast spread in hours for a run time, from the relative sigma. */
export function forecastSpreadHours(hours: number, personal: PersonalEstimates | undefined): number {
  const sigma = personal?.sigma ?? PERSONAL_CONFIG.priorSigmaRuntime;
  return Math.round(hours * sigma * 10) / 10;
}
