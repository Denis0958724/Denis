import type { DeviceKind, Risk } from '../domain/types';

/** All planner constants live here. Changing one requires a test. See docs/PLANNER.md. */
export const PLANNER_CONFIG = {
  /** Simulation step. Steps are cut at every segment boundary. */
  stepMs: 5 * 60_000,
  /** Efficiency of charging from the wall (adapter and battery losses). */
  etaCharge: 0.88,
  /** Efficiency of the battery output for the devices that feed other loads. */
  etaOut: {
    power_station: 0.85,
    ups: 0.85,
    powerbank: 0.8,
    battery_12v: 0.9,
  } as Partial<Record<DeviceKind, number>>,
  etaOutDefault: 1,
  /** Share of capacity kept in reserve, by risk of an unplanned outage. */
  reserve: { low: 0.1, elevated: 0.15, high: 0.2 } as Record<Risk, number>,
  /** Minimum charge target: critical devices (priority 1 and 2) and the rest. */
  baseTargetCritical: 1,
  baseTargetOther: 0.8,
  /** A level older than this is rolled forward from the schedule, drain only. */
  staleLevelMs: 15 * 60_000,
  /** Autonomy is reported up to this many hours. */
  autonomyCapH: 72,
  /** A charge shorter than this is not worth an action. */
  minChargeMin: 3,
  /** A window counts as partially charged when the target is missed by more than this share. */
  partialTolerance: 0.02,
  epsWh: 1e-6,
} as const;

export function etaOut(kind: DeviceKind): number {
  return PLANNER_CONFIG.etaOut[kind] ?? PLANNER_CONFIG.etaOutDefault;
}
