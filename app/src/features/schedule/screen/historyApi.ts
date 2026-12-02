import { useQuery } from '@tanstack/react-query';

import { apiGet } from '@/api/client';
import type { LocationKey } from '@/features/schedule/sync/cache';

import type { HistoryVersion } from './helpers';

export interface ScheduleHistoryResponse {
  region: string;
  provider: string;
  queue: string;
  date: string;
  versions: HistoryVersion[];
  updated_at: string;
}

export function useScheduleHistory(location: LocationKey | null, date: string | null) {
  return useQuery({
    queryKey: ['schedule-history', location?.region ?? '', location?.provider ?? '', location?.queue ?? '', date ?? ''],
    enabled: location !== null && Boolean(date),
    staleTime: 5 * 60_000,
    retry: 1,
    queryFn: () =>
      apiGet<ScheduleHistoryResponse>('/schedule/history', {
        region: location?.region,
        queue: location?.queue,
        provider: location?.provider,
        date: date ?? undefined,
      }),
  });
}
