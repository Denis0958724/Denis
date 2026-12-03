// Polls GET /v1/outage/status and sends anonymous POST /v1/outage/report signals (T-066).
// Disabled in ?demo=1 (0 network requests) and while offline.
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useState } from 'react';

import { api, ApiError } from '@/api/client';
import type { OutageReportState, OutageStatusResponse } from '@/api/types';
import { useDemoStore } from '@/demo/store';
import { useIsOffline } from '@/features/network/useNetwork';
import type { LocationKey } from '@/features/schedule/sync/cache';
import { kv } from '@/storage/kv';

import { generatePseudonymousHash, isValidReportQueue } from './outageState';

const HASH_STORAGE_KEY = 'svitlo:outage_device_hash';
const POLL_INTERVAL_MS = 2 * 60_000;

export type ReportFeedback = 'idle' | 'sending' | 'sent_off' | 'sent_on' | 'rate_limited' | 'error';

export interface OutageStatusHook {
  data: OutageStatusResponse | null;
  localReport: OutageReportState | null;
  feedback: ReportFeedback;
  canReport: boolean;
  report: (state: OutageReportState) => Promise<void>;
}

interface ReportRecord {
  locationKey: string | null;
  localReport: OutageReportState | null;
  feedback: ReportFeedback;
}

async function getOrCreateDeviceHash(): Promise<string> {
  try {
    const existing = await kv.getItem(HASH_STORAGE_KEY);
    if (existing && /^[A-Za-z0-9_-]{16,128}$/.test(existing)) return existing;
    const created = generatePseudonymousHash();
    await kv.setItem(HASH_STORAGE_KEY, created);
    return created;
  } catch {
    return generatePseudonymousHash();
  }
}

export function useOutageStatus(location: LocationKey | null): OutageStatusHook {
  const demoActive = useDemoStore((s) => s.active);
  const offline = useIsOffline();
  const queryClient = useQueryClient();
  const locationKey = location ? `${location.region}:${location.queue}:${location.provider ?? ''}` : null;
  const [record, setRecord] = useState<ReportRecord>({
    locationKey: null,
    localReport: null,
    feedback: 'idle',
  });

  const query = useQuery({
    queryKey: ['outage-status', location?.region ?? '', location?.queue ?? '', location?.provider ?? ''],
    queryFn: () =>
      api.outageStatus({
        region: location!.region,
        queue: location!.queue,
        provider: location!.provider,
      }),
    enabled: Boolean(location) && !demoActive && !offline,
    staleTime: 60_000,
    refetchInterval: POLL_INTERVAL_MS,
    retry: false,
  });

  const canReport = Boolean(location && !demoActive && isValidReportQueue(location.queue));

  const report = useCallback(
    async (state: OutageReportState) => {
      if (!location || demoActive || !isValidReportQueue(location.queue)) return;
      const key = `${location.region}:${location.queue}:${location.provider ?? ''}`;
      // Update the user's own planner right away even if the network fails or is offline.
      if (offline) {
        setRecord({ locationKey: key, localReport: state, feedback: 'error' });
        return;
      }
      setRecord({ locationKey: key, localReport: state, feedback: 'sending' });
      try {
        const device_id_hash = await getOrCreateDeviceHash();
        await api.reportOutage({
          region: location.region,
          queue: location.queue.trim(),
          state,
          device_id_hash,
        });
        setRecord({ locationKey: key, localReport: state, feedback: state === 'off' ? 'sent_off' : 'sent_on' });
        queryClient.invalidateQueries({ queryKey: ['outage-status'] }).catch(() => undefined);
      } catch (err) {
        const feedback: ReportFeedback = err instanceof ApiError && err.status === 429 ? 'rate_limited' : 'error';
        setRecord({ locationKey: key, localReport: state, feedback });
      }
    },
    [demoActive, location, offline, queryClient],
  );

  const sameLocation = record.locationKey === locationKey;
  return {
    data: demoActive ? null : (query.data ?? null),
    localReport: demoActive || !sameLocation ? null : record.localReport,
    feedback: demoActive || !sameLocation ? 'idle' : record.feedback,
    canReport,
    report,
  };
}
