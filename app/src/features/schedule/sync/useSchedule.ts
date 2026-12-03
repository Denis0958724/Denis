import { useQuery } from '@tanstack/react-query';
import { useEffect, useMemo, useState } from 'react';

import { api } from '@/api/client';
import type { ScheduleResponse } from '@/api/types';
import { SCHEDULE_STALE_MS } from '@/config';
import { DEMO_LOCATION, getDemoScheduleResponse } from '@/demo/fixtures';
import { useDemoStore } from '@/demo/store';
import type { ScheduleDay } from '@/domain/types';
import { useIsOffline } from '@/features/network/useNetwork';
import { useSettings } from '@/features/settings/store';
import { kv } from '@/storage/kv';

import { cacheKey, loadCachedSchedule, saveCachedSchedule, type CachedSchedule, type LocationKey } from './cache';

export interface ScheduleState {
  location: LocationKey | null;
  response: ScheduleResponse | null;
  days: ScheduleDay[];
  /** ISO time when the shown data was received from the server. */
  receivedAt: string | null;
  /** Nothing to show yet: no cache and the first request is running. */
  loading: boolean;
  refreshing: boolean;
  /** The last request failed; data, if any, is from the cache. */
  error: Error | null;
  /** The device reports no connection. */
  offline: boolean;
  fromCache: boolean;
  refresh: () => void;
}

export const SCHEDULE_DAYS = 7;

export function useLocation(): LocationKey | null {
  const region = useSettings((s) => s.region);
  const queue = useSettings((s) => s.queue);
  const provider = useSettings((s) => s.provider);
  return useMemo(() => (region && queue ? { region, queue, provider } : null), [region, queue, provider]);
}

export function scheduleQueryKey(loc: LocationKey | null) {
  return ['schedule', loc?.region ?? '', loc?.provider ?? '', loc?.queue ?? ''] as const;
}

export function useSchedule(): ScheduleState {
  const demoActive = useDemoStore((s) => s.active);
  const demoStep = useDemoStore((s) => s.step);
  const location = useLocation();
  const offline = useIsOffline();
  const key = location ? cacheKey(location) : '';
  const [cache, setCache] = useState<{ key: string; value: CachedSchedule | null } | null>(null);

  useEffect(() => {
    if (demoActive || !location) return;
    let alive = true;
    loadCachedSchedule(kv, location).then((value) => {
      if (alive) setCache({ key: cacheKey(location), value });
    });
    return () => {
      alive = false;
    };
  }, [demoActive, location]);

  const cacheReady = !location || cache?.key === key;
  const cached = cache?.key === key ? cache.value : null;

  const query = useQuery({
    queryKey: scheduleQueryKey(location),
    enabled: !demoActive && location !== null,
    staleTime: SCHEDULE_STALE_MS,
    queryFn: async (): Promise<CachedSchedule> => {
      const loc = location as LocationKey;
      const response = await api.schedule({ ...loc, days: SCHEDULE_DAYS });
      const value: CachedSchedule = { response, receivedAt: new Date().toISOString() };
      await saveCachedSchedule(kv, loc, value);
      return value;
    },
  });

  if (demoActive) {
    const response = getDemoScheduleResponse(demoStep);
    return {
      location: DEMO_LOCATION,
      response,
      days: response.days,
      receivedAt: response.updated_at,
      loading: false,
      refreshing: false,
      error: null,
      offline: demoStep === 'offline',
      fromCache: demoStep === 'offline',
      refresh: () => undefined,
    };
  }

  const fresh = query.data ?? null;
  const shown = fresh ?? cached;
  return {
    location,
    response: shown?.response ?? null,
    days: shown?.response.days ?? [],
    receivedAt: shown?.receivedAt ?? null,
    loading: location !== null && !shown && (!cacheReady || query.isPending) && !query.isError,
    refreshing: query.isFetching,
    error: query.error ?? null,
    offline,
    fromCache: !fresh && !!cached,
    refresh: () => {
      query.refetch().catch(() => undefined);
    },
  };
}
