import { useQuery } from '@tanstack/react-query';
import { useEffect, useMemo, useState } from 'react';

import { api } from '@/api/client';
import type { ScheduleResponse } from '@/api/types';
import { SCHEDULE_STALE_MS } from '@/config';
import { DEMO_LOCATION, getDemoScheduleResponse } from '@/demo/fixtures';
import { useDemoStore } from '@/demo/store';
import type { ScheduleDay } from '@/domain/types';
import { useIsOffline } from '@/features/network/useNetwork';
import { mergeScheduleDays } from '@/features/schedule/manual/manualSchedule';
import { manualLocationKey, useManualSchedules } from '@/features/schedule/manual/store';
import { findProvider, useRegions } from '@/features/schedule/sync/useRegions';
import { useSettings } from '@/features/settings/store';
import { kv } from '@/storage/kv';

import { cacheKey, loadCachedSchedule, saveCachedSchedule, type CachedSchedule, type LocationKey } from './cache';

export interface ScheduleState {
  location: LocationKey | null;
  response: ScheduleResponse | null;
  days: ScheduleDay[];
  /** Official days received from server/cache before merging local manual entries. */
  officialDays: ScheduleDay[];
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
  const { regions } = useRegions();
  const { region: regionInfo } = findProvider(regions, location?.region ?? null, location?.provider);
  const isAutoRegion = !regionInfo || regionInfo.coverage === 'auto';
  const manualByDate = useManualSchedules((s) => (location ? s.byLocation[manualLocationKey(location)] : undefined));
  const key = location ? cacheKey(location) : '';
  const [cache, setCache] = useState<{ key: string; value: CachedSchedule | null } | null>(null);

  useEffect(() => {
    if (demoActive || !location || !isAutoRegion) return;
    let alive = true;
    loadCachedSchedule(kv, location).then((value) => {
      if (alive) setCache({ key: cacheKey(location), value });
    });
    return () => {
      alive = false;
    };
  }, [demoActive, isAutoRegion, location]);

  const cacheReady = !location || !isAutoRegion || cache?.key === key;
  const cached = isAutoRegion && cache?.key === key ? cache.value : null;

  const query = useQuery({
    queryKey: scheduleQueryKey(location),
    enabled: !demoActive && location !== null && isAutoRegion,
    staleTime: SCHEDULE_STALE_MS,
    queryFn: async (): Promise<CachedSchedule> => {
      const loc = location as LocationKey;
      const response = await api.schedule({ ...loc, days: SCHEDULE_DAYS });
      const value: CachedSchedule = { response, receivedAt: new Date().toISOString() };
      await saveCachedSchedule(kv, loc, value);
      return value;
    },
  });

  const fresh = isAutoRegion ? (query.data ?? null) : null;
  const shown = fresh ?? cached;
  const manualDays = useMemo(() => (manualByDate ? Object.values(manualByDate) : []), [manualByDate]);
  const officialDays = useMemo(() => shown?.response.days ?? [], [shown]);
  const mergedDays = useMemo(
    () => mergeScheduleDays(officialDays, manualDays, { isAutoRegion }),
    [officialDays, manualDays, isAutoRegion],
  );

  if (demoActive) {
    const response = getDemoScheduleResponse(demoStep);
    return {
      location: DEMO_LOCATION,
      response,
      days: response.days,
      officialDays: response.days,
      receivedAt: response.updated_at,
      loading: false,
      refreshing: false,
      error: null,
      offline: demoStep === 'offline',
      fromCache: demoStep === 'offline',
      refresh: () => undefined,
    };
  }

  return {
    location,
    response: shown?.response ?? null,
    days: mergedDays,
    officialDays,
    receivedAt: shown?.receivedAt ?? null,
    loading: isAutoRegion && location !== null && !shown && manualDays.length === 0 && (!cacheReady || query.isPending) && !query.isError,
    refreshing: isAutoRegion ? query.isFetching : false,
    error: isAutoRegion ? (query.error ?? null) : null,
    offline,
    fromCache: isAutoRegion ? !fresh && !!cached : false,
    refresh: () => {
      if (isAutoRegion) query.refetch().catch(() => undefined);
    },
  };
}
