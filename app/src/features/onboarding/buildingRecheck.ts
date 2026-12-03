import { kv } from '@/storage/kv';
import type { KeyValueStorage } from '@/storage/types';

import { addressApi } from './addressApi';

export const BUILDING_RECHECK_KV_KEY = 'address.recheck.v1';
export const RECHECK_INTERVAL_MS = 24 * 60 * 60 * 1000;

interface RecheckRecord {
  buildingId: string;
  checkedAt: number;
}

export interface BuildingRecheckParams {
  region: string;
  provider?: string | null;
  queue: string;
  buildingId: string;
  address?: string | null;
  nowMs?: number;
  fetchGroup?: typeof addressApi.group;
  store?: KeyValueStorage;
}

export interface BuildingRecheckResult {
  checked: boolean;
  changed: boolean;
  nextQueue?: string;
  nextProvider?: string;
}

async function readRecord(store: KeyValueStorage): Promise<RecheckRecord | null> {
  try {
    const raw = await store.getItem(BUILDING_RECHECK_KV_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<RecheckRecord>;
    if (typeof parsed.buildingId !== 'string' || typeof parsed.checkedAt !== 'number') {
      return null;
    }
    return { buildingId: parsed.buildingId, checkedAt: parsed.checkedAt };
  } catch {
    return null;
  }
}

/**
 * Re-checks the building's assigned queue via POST /v1/address/group at most once per 24 hours
 * (D-014: operators occasionally move buildings between queues). Network failures are ignored.
 */
export async function recheckBuildingGroup({
  region,
  provider = null,
  queue,
  buildingId,
  nowMs = Date.now(),
  fetchGroup = addressApi.group,
  store = kv,
}: BuildingRecheckParams): Promise<BuildingRecheckResult> {
  const existing = await readRecord(store);
  if (
    existing &&
    existing.buildingId === buildingId &&
    nowMs - existing.checkedAt < RECHECK_INTERVAL_MS
  ) {
    return { checked: false, changed: false };
  }

  try {
    const res = await fetchGroup({ region, provider, building_id: buildingId });
    await store
      .setItem(BUILDING_RECHECK_KV_KEY, JSON.stringify({ buildingId, checkedAt: nowMs }))
      .catch(() => undefined);

    const nextQueue = res.days[0]?.queue;
    const nextProvider = res.provider || provider || undefined;
    if (nextQueue && (nextQueue !== queue || (nextProvider && nextProvider !== provider))) {
      return {
        checked: true,
        changed: true,
        nextQueue,
        nextProvider,
      };
    }
    return { checked: true, changed: false };
  } catch {
    return { checked: false, changed: false };
  }
}
