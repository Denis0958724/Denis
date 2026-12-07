// Pure serialization, validation, and conflict-free merge for optional cloud sync (T-151).
// Privacy invariant: street address and operator buildingId NEVER enter CloudUserDoc.

import { DEVICE_KINDS, type Device, type DeviceKind, type LevelSource, type PersonalEstimates, type Priority } from '@/domain/types';
import type { Language, ThemeMode } from '@/features/settings/store';

export const CLOUD_SCHEMA_VERSION = 1 as const;
export const MAX_CLOUD_DEVICES = 50;

export interface CloudSettings {
  language: Language;
  themeMode: ThemeMode;
  region: string | null;
  queue: string | null;
  provider: string | null;
  notifyLeadMinutes: number;
}

export interface CloudUserDoc {
  schemaVersion: typeof CLOUD_SCHEMA_VERSION;
  updatedAt: string;
  settings: CloudSettings;
  devices: Device[];
}

export interface LocalSyncSnapshot {
  updatedAt: string | null;
  language: Language;
  themeMode: ThemeMode;
  region: string | null;
  queue: string | null;
  provider: string | null;
  address: string | null;
  buildingId: string | null;
  notifyLeadMinutes: number;
  onboarded: boolean;
  devices: Device[];
}

export interface MergedSyncResult {
  settings: {
    language: Language;
    themeMode: ThemeMode;
    region: string | null;
    queue: string | null;
    provider: string | null;
    address: string | null;
    buildingId: string | null;
    notifyLeadMinutes: number;
    onboarded: boolean;
  };
  devices: Device[];
  changedLocal: boolean;
  needsPush: boolean;
}

const VALID_KINDS = new Set<string>(DEVICE_KINDS);
const VALID_SOURCES = new Set<string>(['manual', 'photo', 'estimate']);
const VALID_LANGS = new Set<string>(['uk', 'en']);
const VALID_THEMES = new Set<string>(['auto', 'light', 'dark']);

function clampStr(v: unknown, maxLen: number): string | null {
  if (typeof v !== 'string') return null;
  const trimmed = v.trim();
  if (!trimmed) return null;
  return trimmed.slice(0, maxLen);
}

function finiteNonNeg(v: unknown): number | undefined {
  return typeof v === 'number' && Number.isFinite(v) && v >= 0 ? v : undefined;
}

function sanitizePersonal(raw: unknown): PersonalEstimates | undefined {
  if (typeof raw !== 'object' || raw === null) return undefined;
  const r = raw as Record<string, unknown>;
  const capacityScale = finiteNonNeg(r.capacityScale);
  const chargeRateScale = finiteNonNeg(r.chargeRateScale);
  const sigma = finiteNonNeg(r.sigma);
  const n = typeof r.n === 'number' && Number.isInteger(r.n) && r.n >= 0 ? r.n : undefined;
  if (capacityScale === undefined || chargeRateScale === undefined || sigma === undefined || n === undefined) {
    return undefined;
  }
  const out: PersonalEstimates = { capacityScale, chargeRateScale, sigma, n };
  const drawW = finiteNonNeg(r.drawW);
  if (drawW !== undefined) out.drawW = drawW;
  return out;
}

/** Strips undefined keys (rejected by Firestore) and validates a Device record. */
export function sanitizeDevice(raw: unknown): Device | null {
  if (typeof raw !== 'object' || raw === null) return null;
  const r = raw as Record<string, unknown>;
  const id = clampStr(r.id, 80);
  const kind = typeof r.kind === 'string' && VALID_KINDS.has(r.kind) ? (r.kind as DeviceKind) : null;
  const name = clampStr(r.name, 80);
  const levelAt = clampStr(r.levelAt, 40);
  const levelSource =
    typeof r.levelSource === 'string' && VALID_SOURCES.has(r.levelSource)
      ? (r.levelSource as LevelSource)
      : 'manual';
  const priority =
    r.priority === 1 || r.priority === 2 || r.priority === 3 || r.priority === 4 ? (r.priority as Priority) : 3;
  const chargeInputW = finiteNonNeg(r.chargeInputW);
  const rawLevel = typeof r.level === 'number' && Number.isFinite(r.level) ? r.level : NaN;
  const capacityWh =
    r.capacityWh === null ? null : finiteNonNeg(r.capacityWh) !== undefined ? (r.capacityWh as number) : undefined;

  if (!id || !kind || !name || !levelAt || chargeInputW === undefined || Number.isNaN(rawLevel) || capacityWh === undefined) {
    return null;
  }

  const out: Device = {
    id,
    kind,
    name,
    capacityWh,
    level: Math.min(1, Math.max(0, rawLevel)),
    levelAt,
    levelSource,
    chargeInputW,
    priority,
  };

  const catalogId = clampStr(r.catalogId, 80);
  if (catalogId) out.catalogId = catalogId;
  const outputW = finiteNonNeg(r.outputW);
  if (outputW !== undefined) out.outputW = outputW;
  const drawW = finiteNonNeg(r.drawW);
  if (drawW !== undefined) out.drawW = drawW;
  if (r.poweredBy === null) {
    out.poweredBy = null;
  } else {
    const poweredBy = clampStr(r.poweredBy, 80);
    if (poweredBy) out.poweredBy = poweredBy;
  }
  const personal = sanitizePersonal(r.personal);
  if (personal) out.personal = personal;

  return out;
}

export function buildCloudPayload(
  settings: Pick<LocalSyncSnapshot, 'language' | 'themeMode' | 'region' | 'queue' | 'provider' | 'notifyLeadMinutes'>,
  devices: readonly Device[],
  updatedAt: string,
): CloudUserDoc {
  const cleanDevices: Device[] = [];
  for (const d of devices) {
    const clean = sanitizeDevice(d);
    if (clean) cleanDevices.push(clean);
    if (cleanDevices.length >= MAX_CLOUD_DEVICES) break;
  }

  const lead = Number.isFinite(settings.notifyLeadMinutes)
    ? Math.min(180, Math.max(0, Math.round(settings.notifyLeadMinutes)))
    : 30;

  return {
    schemaVersion: CLOUD_SCHEMA_VERSION,
    updatedAt: updatedAt.slice(0, 40),
    settings: {
      language: VALID_LANGS.has(settings.language) ? settings.language : 'uk',
      themeMode: VALID_THEMES.has(settings.themeMode) ? settings.themeMode : 'auto',
      region: clampStr(settings.region, 64),
      queue: clampStr(settings.queue, 32),
      provider: clampStr(settings.provider, 64),
      notifyLeadMinutes: lead,
    },
    devices: cleanDevices,
  };
}

export function validateCloudPayload(raw: unknown): CloudUserDoc | null {
  if (typeof raw !== 'object' || raw === null) return null;
  const r = raw as Record<string, unknown>;
  if (r.schemaVersion !== CLOUD_SCHEMA_VERSION) return null;
  const updatedAt = clampStr(r.updatedAt, 40);
  if (!updatedAt || updatedAt.length < 10) return null;
  if (typeof r.settings !== 'object' || r.settings === null) return null;
  if (!Array.isArray(r.devices)) return null;

  const s = r.settings as Record<string, unknown>;
  if (typeof s.language !== 'string' || !VALID_LANGS.has(s.language)) return null;
  if (typeof s.themeMode !== 'string' || !VALID_THEMES.has(s.themeMode)) return null;
  if (typeof s.notifyLeadMinutes !== 'number' || !Number.isFinite(s.notifyLeadMinutes)) return null;

  const cleanDevices: Device[] = [];
  for (const item of r.devices) {
    const clean = sanitizeDevice(item);
    if (clean) cleanDevices.push(clean);
    if (cleanDevices.length >= MAX_CLOUD_DEVICES) break;
  }

  return {
    schemaVersion: CLOUD_SCHEMA_VERSION,
    updatedAt,
    settings: {
      language: s.language as Language,
      themeMode: s.themeMode as ThemeMode,
      region: clampStr(s.region, 64),
      queue: clampStr(s.queue, 32),
      provider: clampStr(s.provider, 64),
      notifyLeadMinutes: Math.min(180, Math.max(0, Math.round(s.notifyLeadMinutes))),
    },
    devices: cleanDevices,
  };
}

function parseIsoMs(iso: string | null | undefined): number {
  if (!iso) return 0;
  const ms = Date.parse(iso);
  return Number.isFinite(ms) ? ms : 0;
}

function devicesEqual(a: readonly Device[], b: readonly Device[]): boolean {
  if (a.length !== b.length) return false;
  return JSON.stringify(a) === JSON.stringify(b);
}

/**
 * Merges local and remote snapshots without losing devices or leaking local street address.
 * - Devices: union by id; on matching id, the newer levelAt wins (local wins on tie).
 * - Settings: if local has no location yet, remote location is adopted; otherwise newer updatedAt wins.
 * - Local address/buildingId are preserved whenever region/queue/provider stay the same.
 */
export function mergeCloudSnapshot(local: LocalSyncSnapshot, remote: CloudUserDoc): MergedSyncResult {
  const localById = new Map(local.devices.map((d) => [d.id, d]));
  const mergedMap = new Map<string, Device>();

  for (const d of local.devices) {
    mergedMap.set(d.id, d);
  }
  for (const rd of remote.devices) {
    const ld = localById.get(rd.id);
    if (!ld) {
      mergedMap.set(rd.id, rd);
    } else if (parseIsoMs(rd.levelAt) > parseIsoMs(ld.levelAt)) {
      mergedMap.set(rd.id, rd);
    }
  }

  const mergedDevices = Array.from(mergedMap.values()).slice(0, MAX_CLOUD_DEVICES);
  const localEmptyLocation = !local.region || !local.queue;
  const remoteHasLocation = Boolean(remote.settings.region && remote.settings.queue);
  const remoteNewer = parseIsoMs(remote.updatedAt) > parseIsoMs(local.updatedAt);
  const adoptRemoteSettings = (localEmptyLocation && remoteHasLocation) || remoteNewer;

  const nextRegion = adoptRemoteSettings ? remote.settings.region : local.region;
  const nextQueue = adoptRemoteSettings ? remote.settings.queue : local.queue;
  const nextProvider = adoptRemoteSettings ? remote.settings.provider : local.provider;
  const sameLocation = nextRegion === local.region && nextQueue === local.queue && nextProvider === local.provider;

  const nextSettings = {
    language: adoptRemoteSettings ? remote.settings.language : local.language,
    themeMode: adoptRemoteSettings ? remote.settings.themeMode : local.themeMode,
    region: nextRegion,
    queue: nextQueue,
    provider: nextProvider,
    address: sameLocation ? local.address : null,
    buildingId: sameLocation ? local.buildingId : null,
    notifyLeadMinutes: adoptRemoteSettings ? remote.settings.notifyLeadMinutes : local.notifyLeadMinutes,
    onboarded: local.onboarded || Boolean(nextRegion && nextQueue),
  };

  const settingsChangedLocal =
    nextSettings.language !== local.language ||
    nextSettings.themeMode !== local.themeMode ||
    nextSettings.region !== local.region ||
    nextSettings.queue !== local.queue ||
    nextSettings.provider !== local.provider ||
    nextSettings.notifyLeadMinutes !== local.notifyLeadMinutes ||
    nextSettings.onboarded !== local.onboarded;

  const devicesChangedLocal = !devicesEqual(mergedDevices, local.devices);
  const changedLocal = settingsChangedLocal || devicesChangedLocal;

  const remoteClean = buildCloudPayload(remote.settings, remote.devices, remote.updatedAt);
  const mergedAsCloud = buildCloudPayload(nextSettings, mergedDevices, remote.updatedAt);
  const needsPush =
    JSON.stringify(mergedAsCloud.settings) !== JSON.stringify(remoteClean.settings) ||
    !devicesEqual(mergedAsCloud.devices, remoteClean.devices);

  return {
    settings: nextSettings,
    devices: mergedDevices,
    changedLocal,
    needsPush,
  };
}
