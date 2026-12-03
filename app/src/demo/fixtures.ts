import type { ScheduleResponse } from '@/api/types';
import type { Device, ScheduleDay, ScheduleSlot } from '@/domain/types';
import type { HistoryVersion } from '@/features/schedule/screen/helpers';
import type { ScheduleHistoryResponse } from '@/features/schedule/screen/historyApi';
import type { LocationKey } from '@/features/schedule/sync/cache';

export type DemoStep = 'normal' | 'changed' | 'emergency' | 'offline';

export const DEMO_STEPS: readonly DemoStep[] = ['normal', 'changed', 'emergency', 'offline'];

export const DEMO_TODAY = '2026-12-03';
export const DEMO_TOMORROW = '2026-12-04';
export const DEMO_NOW_ISO = '2026-12-03T10:00:00+02:00';
export const DEMO_NOW_MS = Date.parse(DEMO_NOW_ISO);

export const DEMO_LOCATION: LocationKey = {
  region: 'kyiv-city',
  queue: '19.1',
  provider: 'dtek-kyiv',
};

const SOURCE_URL = 'https://www.dtek-kem.com.ua/ua/shutdowns';

function slotRange(start: string, end: string, state: ScheduleSlot['state']): ScheduleSlot {
  return { start, end, state };
}

const SLOTS_V1_TODAY: ScheduleSlot[] = [
  slotRange('00:00', '03:30', 'on'),
  slotRange('03:30', '07:00', 'off'),
  slotRange('07:00', '12:00', 'on'),
  slotRange('12:00', '15:30', 'off'),
  slotRange('15:30', '20:00', 'on'),
  slotRange('20:00', '23:00', 'off'),
  slotRange('23:00', '24:00', 'on'),
];

const SLOTS_V2_TODAY: ScheduleSlot[] = [
  slotRange('00:00', '03:30', 'on'),
  slotRange('03:30', '07:00', 'off'),
  slotRange('07:00', '11:30', 'on'),
  slotRange('11:30', '15:30', 'off'),
  slotRange('15:30', '20:00', 'on'),
  slotRange('20:00', '23:00', 'off'),
  slotRange('23:00', '24:00', 'on'),
];

const SLOTS_V3_TODAY: ScheduleSlot[] = [
  slotRange('00:00', '03:30', 'on'),
  slotRange('03:30', '07:00', 'off'),
  slotRange('07:00', '11:00', 'on'),
  slotRange('11:00', '15:00', 'off'),
  slotRange('15:00', '19:30', 'on'),
  slotRange('19:30', '23:00', 'off'),
  slotRange('23:00', '24:00', 'on'),
];

const SLOTS_TOMORROW: ScheduleSlot[] = [
  slotRange('00:00', '08:00', 'on'),
  slotRange('08:00', '12:00', 'off'),
  slotRange('12:00', '18:00', 'on'),
  slotRange('18:00', '22:00', 'off'),
  slotRange('22:00', '24:00', 'on'),
];

const SLOTS_TOMORROW_CHANGED: ScheduleSlot[] = [
  slotRange('00:00', '07:30', 'on'),
  slotRange('07:30', '11:30', 'off'),
  slotRange('11:30', '17:30', 'on'),
  slotRange('17:30', '21:30', 'off'),
  slotRange('21:30', '24:00', 'on'),
];

export const DEMO_DEVICES: Device[] = [
  {
    id: 'demo_pb',
    name: 'Павербанк',
    kind: 'powerbank',
    priority: 1,
    capacityWh: 74,
    level: 0.55,
    levelAt: DEMO_NOW_ISO,
    levelSource: 'photo',
    chargeInputW: 20,
    outputW: 20,
    drawW: 0,
    poweredBy: null,
  },
  {
    id: 'demo_router',
    name: 'Роутер',
    kind: 'router',
    priority: 1,
    capacityWh: null,
    level: 1,
    levelAt: DEMO_NOW_ISO,
    levelSource: 'manual',
    chargeInputW: 0,
    drawW: 10,
    poweredBy: 'demo_pb',
  },
  {
    id: 'demo_station',
    name: 'Зарядна станція',
    kind: 'power_station',
    priority: 2,
    capacityWh: 512,
    level: 0.45,
    levelAt: DEMO_NOW_ISO,
    levelSource: 'manual',
    chargeInputW: 300,
    outputW: 600,
    drawW: 0,
    poweredBy: null,
  },
  {
    id: 'demo_laptop',
    name: 'Ноутбук',
    kind: 'laptop',
    priority: 3,
    capacityWh: 60,
    level: 0.7,
    levelAt: DEMO_NOW_ISO,
    levelSource: 'manual',
    chargeInputW: 65,
    drawW: 30,
    poweredBy: 'demo_station',
  },
];

function makeDay(
  date: string,
  slots: ScheduleSlot[],
  opts: {
    status?: ScheduleDay['status'];
    versionHash: string;
    fetchedAt: string;
    changedAt?: string;
    previousSlots?: ScheduleSlot[];
    previousStatus?: ScheduleDay['previous_status'];
  },
): ScheduleDay {
  return {
    region: DEMO_LOCATION.region,
    provider: DEMO_LOCATION.provider ?? 'dtek-kyiv',
    queue: DEMO_LOCATION.queue,
    date,
    status: opts.status ?? 'schedule',
    slots,
    source_url: SOURCE_URL,
    fetched_at: opts.fetchedAt,
    version_hash: opts.versionHash,
    kind: 'official',
    ...(opts.changedAt ? { changed_at: opts.changedAt } : {}),
    ...(opts.previousSlots ? { previous_slots: opts.previousSlots } : {}),
    ...(opts.previousStatus ? { previous_status: opts.previousStatus } : {}),
  };
}

export function getDemoScheduleResponse(step: DemoStep): ScheduleResponse {
  if (step === 'normal') {
    const fetchedAt = '2026-12-03T08:10:00+02:00';
    return {
      region: DEMO_LOCATION.region,
      provider: DEMO_LOCATION.provider ?? 'dtek-kyiv',
      queue: DEMO_LOCATION.queue,
      days: [
        makeDay(DEMO_TODAY, SLOTS_V1_TODAY, { versionHash: 'demo:v1', fetchedAt }),
        makeDay(DEMO_TOMORROW, SLOTS_TOMORROW, { versionHash: 'demo:tm-v1', fetchedAt }),
      ],
      updated_at: fetchedAt,
      version_hash: 'demo:normal-v1',
      changes_today: 0,
    };
  }

  if (step === 'emergency') {
    const fetchedAt = '2026-12-03T09:55:00+02:00';
    return {
      region: DEMO_LOCATION.region,
      provider: DEMO_LOCATION.provider ?? 'dtek-kyiv',
      queue: DEMO_LOCATION.queue,
      days: [
        makeDay(DEMO_TODAY, [], {
          status: 'emergency',
          versionHash: 'demo:emergency-v4',
          fetchedAt,
          changedAt: fetchedAt,
          previousSlots: SLOTS_V3_TODAY,
          previousStatus: 'schedule',
        }),
        makeDay(DEMO_TOMORROW, SLOTS_TOMORROW_CHANGED, {
          versionHash: 'demo:tm-v2',
          fetchedAt,
        }),
      ],
      updated_at: fetchedAt,
      version_hash: 'demo:emergency-v4',
      changes_today: 3,
    };
  }

  // Both 'changed' and 'offline' present the updated schedule with changed_at and previous_slots.
  const fetchedAt = '2026-12-03T09:50:00+02:00';
  return {
    region: DEMO_LOCATION.region,
    provider: DEMO_LOCATION.provider ?? 'dtek-kyiv',
    queue: DEMO_LOCATION.queue,
    days: [
      makeDay(DEMO_TODAY, SLOTS_V3_TODAY, {
        versionHash: 'demo:v3',
        fetchedAt,
        changedAt: fetchedAt,
        previousSlots: SLOTS_V1_TODAY,
        previousStatus: 'schedule',
      }),
      makeDay(DEMO_TOMORROW, SLOTS_TOMORROW_CHANGED, {
        versionHash: 'demo:tm-v2',
        fetchedAt,
        changedAt: fetchedAt,
        previousSlots: SLOTS_TOMORROW,
        previousStatus: 'schedule',
      }),
    ],
    updated_at: fetchedAt,
    version_hash: 'demo:changed-v3',
    changes_today: 2,
  };
}

export function getDemoHistoryResponse(step: DemoStep, date: string | null): ScheduleHistoryResponse | null {
  if (!date || date !== DEMO_TODAY) return null;
  const v1: HistoryVersion = {
    version_hash: 'demo:v1',
    fetched_at: '2026-12-03T08:10:00+02:00',
    last_seen_at: '2026-12-03T09:05:00+02:00',
    status: 'schedule',
    slots: SLOTS_V1_TODAY,
    is_current: step === 'normal',
  };
  if (step === 'normal') {
    return {
      region: DEMO_LOCATION.region,
      provider: DEMO_LOCATION.provider ?? 'dtek-kyiv',
      queue: DEMO_LOCATION.queue,
      date: DEMO_TODAY,
      versions: [v1],
      updated_at: v1.fetched_at,
    };
  }
  const v2: HistoryVersion = {
    version_hash: 'demo:v2',
    fetched_at: '2026-12-03T09:10:00+02:00',
    last_seen_at: '2026-12-03T09:48:00+02:00',
    status: 'schedule',
    slots: SLOTS_V2_TODAY,
    is_current: false,
  };
  const v3: HistoryVersion = {
    version_hash: 'demo:v3',
    fetched_at: '2026-12-03T09:50:00+02:00',
    last_seen_at: '2026-12-03T09:55:00+02:00',
    status: 'schedule',
    slots: SLOTS_V3_TODAY,
    is_current: step === 'changed' || step === 'offline',
  };
  const versions = [v1, v2, v3];
  if (step === 'emergency') {
    versions.push({
      version_hash: 'demo:emergency-v4',
      fetched_at: '2026-12-03T09:55:00+02:00',
      last_seen_at: '2026-12-03T10:00:00+02:00',
      status: 'emergency',
      slots: [],
      is_current: true,
    });
  }
  return {
    region: DEMO_LOCATION.region,
    provider: DEMO_LOCATION.provider ?? 'dtek-kyiv',
    queue: DEMO_LOCATION.queue,
    date: DEMO_TODAY,
    versions,
    updated_at: versions[versions.length - 1].fetched_at,
  };
}
