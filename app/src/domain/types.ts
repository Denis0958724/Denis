// Domain types shared by the app, the planner and the API client.
// Authoritative description: docs/CONTRACTS.md (sections 1 and 3).

export type DeviceKind =
  | 'powerbank'
  | 'power_station'
  | 'laptop'
  | 'smartphone'
  | 'tablet'
  | 'router'
  | 'ups'
  | 'rechargeable_lamp'
  | 'battery_12v'
  | 'other';

export const DEVICE_KINDS: readonly DeviceKind[] = [
  'powerbank',
  'power_station',
  'laptop',
  'smartphone',
  'tablet',
  'router',
  'ups',
  'rechargeable_lamp',
  'battery_12v',
  'other',
];

/** 1 connectivity, 2 light, 3 work and study, 4 everything else. */
export type Priority = 1 | 2 | 3 | 4;

export type SlotState = 'on' | 'off' | 'maybe';
export type ScheduleStatus = 'schedule' | 'waiting' | 'emergency';
export type ScheduleKind = 'official' | 'forecast' | 'photo' | 'manual';

export interface ScheduleSlot {
  /** Wall-clock time in Europe/Kyiv, "HH:MM". */
  start: string;
  /** Wall-clock time in Europe/Kyiv, "HH:MM" or "24:00". */
  end: string;
  state: SlotState;
}

export interface ScheduleDay {
  region: string;
  provider: string;
  queue: string;
  /** Calendar date, "YYYY-MM-DD", Europe/Kyiv. */
  date: string;
  status: ScheduleStatus;
  slots: ScheduleSlot[];
  source_url: string;
  fetched_at: string;
  version_hash: string;
  kind: ScheduleKind;
  /** ISO time when this version replaced the previous one (CONTRACTS D-008). */
  changed_at?: string;
  previous_slots?: ScheduleSlot[];
  previous_status?: ScheduleStatus;
}

export interface PersonalEstimates {
  /** Multiplier of the catalog capacity (1 means as listed). */
  capacityScale: number;
  /** Multiplier of the catalog charge rate. */
  chargeRateScale: number;
  /** Measured average draw in watts, if it could be told apart from the capacity (usually it cannot). */
  drawW?: number;
  /** Relative error of the run time forecast: 0.12 means plus or minus 12 percent (multiply by the hours). */
  sigma: number;
  /** Number of measurements the estimate is based on. */
  n: number;
}

export type LevelSource = 'manual' | 'photo' | 'estimate';

export interface Device {
  id: string;
  kind: DeviceKind;
  name: string;
  catalogId?: string;
  /** Battery capacity in Wh, or null when the device has no battery (a router without a UPS). */
  capacityWh: number | null;
  /** State of charge, 0..1. */
  level: number;
  /** ISO time when the level was measured or entered. */
  levelAt: string;
  levelSource: LevelSource;
  /** Real power taken from the wall socket while charging, in watts. */
  chargeInputW: number;
  /** Maximum output power, in watts (stations, UPS, power banks). */
  outputW?: number;
  /** Own consumption in operation, in watts (laptop, router, lamp). */
  drawW?: number;
  /** Id of the device that powers this one when there is no mains power. */
  poweredBy?: string | null;
  priority: Priority;
  personal?: PersonalEstimates;
}

export type PowerNow = 'on' | 'off' | 'unknown';
export type Risk = 'low' | 'elevated' | 'high';
export type PlanMode = 'normal' | 'economy' | 'emergency';

export interface PlannerPrefs {
  /** Limit of the extension cord or socket, in watts. */
  outletLimitW?: number;
  /** Lead time for warnings, in minutes. */
  leadMinutes: number;
}

export interface PlannerInput {
  /** ISO time with an offset. The planner never reads the clock itself. */
  now: string;
  horizonHours: 24 | 48;
  days: ScheduleDay[];
  powerNow: PowerNow;
  /** A confirmed unplanned outage with unknown end (server or user reports). */
  outageConfirmed?: boolean;
  risk: Risk;
  devices: Device[];
  prefs: PlannerPrefs;
}

export type PlanActionKind = 'charge' | 'unplug' | 'switch_to_economy' | 'check';

export type ReasonParams = Record<string, string | number>;

export interface PlanAction {
  id: string;
  /** ISO time when to do it. */
  at: string;
  kind: PlanActionKind;
  deviceId: string;
  /** Charge up to this share, 0..1. */
  targetLevel?: number;
  durationMin?: number;
  reasonKey: string;
  reasonParams: ReasonParams;
}

export interface PlanForecast {
  deviceId: string;
  priority: Priority;
  /** True when nothing draws power from this device, so a run time is meaningless. */
  idle: boolean;
  /** ISO time when the device stops during the horizon, or null if it lasts. */
  runsUntil: string | null;
  /** Hours the device lasts from its current level without mains power (capped at 72). */
  autonomyH: number | null;
  /** The same as runsUntil when low priority loads are switched off, if that helps. */
  economyRunsUntil?: string | null;
}

export interface PlanWarning {
  key: string;
  params: ReasonParams;
}

export interface Plan {
  generatedAt: string;
  horizonHours: number;
  mode: PlanMode;
  actions: PlanAction[];
  forecasts: PlanForecast[];
  warnings: PlanWarning[];
}
