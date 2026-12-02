import type { ScheduleResponse } from '@/api/types';
import type { KeyValueStorage } from '@/storage/types';

export interface LocationKey {
  region: string;
  queue: string;
  provider?: string | null;
}

export interface CachedSchedule {
  response: ScheduleResponse;
  /** ISO time when the app received this response from the server. */
  receivedAt: string;
}

const PREFIX = 'schedule.v1:';

export function cacheKey(loc: LocationKey): string {
  return `${PREFIX}${loc.region}|${loc.provider ?? ''}|${loc.queue}`;
}

export async function loadCachedSchedule(kv: KeyValueStorage, loc: LocationKey): Promise<CachedSchedule | null> {
  try {
    const raw = await kv.getItem(cacheKey(loc));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as CachedSchedule;
    if (!parsed?.response || !Array.isArray(parsed.response.days) || typeof parsed.receivedAt !== 'string') return null;
    return parsed;
  } catch {
    return null;
  }
}

export async function saveCachedSchedule(kv: KeyValueStorage, loc: LocationKey, value: CachedSchedule): Promise<void> {
  try {
    await kv.setItem(cacheKey(loc), JSON.stringify(value));
  } catch {
    // Storage full or unavailable: the app still works with data in memory.
  }
}
