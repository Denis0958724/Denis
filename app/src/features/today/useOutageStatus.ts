// Polls GET /v1/outage/status and sends anonymous POST /v1/outage/report signals (T-066).
// Disabled in ?demo=1 (0 network requests) and while offline.
// Persists the user's own recent report in KV with a 3-hour TTL so it survives reload and expires automatically.
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useState } from 'react';

import { api, ApiError } from '@/api/client';
import type { OutageReportState, OutageStatusResponse } from '@/api/types';
import { useDemoStore } from '@/demo/store';
import { useIsOffline } from '@/features/network/useNetwork';
import type { LocationKey } from '@/features/schedule/sync/cache';
import { kv } from '@/storage/kv';

import {
  activeLocalReport,
  generatePseudonymousHash,
  isValidReportQueue,
  OUTAGE_DEVICE_HASH_KEY,
  OUTAGE_LOCAL_REPORT_KEY,
  parseStoredLocalReport,
  type StoredLocalReport,
} from './outageState';

const POLL_INTERVAL_MS = 2 * 60_000;

export type ReportFeedback = 'idle' | 'sending' | 'sent_off' | 'sent_on' | 'rate_limited' | 'error';

export interface OutageStatusHook {
  data: OutageStatusResponse | null;
  localReport: OutageReportState | null;
  localReportAt: number | null;
  feedback: ReportFeedback;
  canReport: boolean;
  report: (state: OutageReportState) => Promise<void>;
  clearLocalReport: () => Promise<void>;
}

interface FeedbackRecord {
  locationKey: string | null;
  feedback: ReportFeedback;
}

async function getOrCreateDeviceHash(): Promise<string> {
  try {
    const existing = await kv.getItem(OUTAGE_DEVICE_HASH_KEY);
    if (existing && /^[A-Za-z0-9_-]{16,128}$/.test(existing)) return existing;
    const created = generatePseudonymousHash();
    await kv.setItem(OUTAGE_DEVICE_HASH_KEY, created);
    return created;
  } catch {
    return generatePseudonymousHash();
  }
}

export function useOutageStatus(location: LocationKey | null, nowMs: number): OutageStatusHook {
  const demoActive = useDemoStore((s) => s.active);
  const offline = useIsOffline();
  const queryClient = useQueryClient();
  const locationKey = location ? `${location.region}:${location.queue}:${location.provider ?? ''}` : null;
  const [storedReport, setStoredReport] = useState<StoredLocalReport | null>(null);
  const [feedbackRec, setFeedbackRec] = useState<FeedbackRecord>({
    locationKey: null,
    feedback: 'idle',
  });

  useEffect(() => {
    if (demoActive || !locationKey) return;
    let alive = true;
    kv.getItem(OUTAGE_LOCAL_REPORT_KEY)
      .then((raw) => {
        if (!alive) return;
        const parsed = parseStoredLocalReport(raw);
        if (parsed && activeLocalReport(parsed, locationKey, Date.now())) {
          setStoredReport(parsed);
        } else {
          setStoredReport(null);
          if (parsed && parsed.locationKey === locationKey) {
            kv.removeItem(OUTAGE_LOCAL_REPORT_KEY).catch(() => undefined);
          }
        }
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, [demoActive, locationKey]);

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
      const nextStored: StoredLocalReport = { locationKey: key, state, at: Date.now() };
      setStoredReport(nextStored);
      kv.setItem(OUTAGE_LOCAL_REPORT_KEY, JSON.stringify(nextStored)).catch(() => undefined);
      // Update the user's own planner right away even if the network fails or is offline.
      if (offline) {
        setFeedbackRec({ locationKey: key, feedback: 'error' });
        return;
      }
      setFeedbackRec({ locationKey: key, feedback: 'sending' });
      try {
        const device_id_hash = await getOrCreateDeviceHash();
        await api.reportOutage({
          region: location.region,
          queue: location.queue.trim(),
          state,
          device_id_hash,
        });
        setFeedbackRec({ locationKey: key, feedback: state === 'off' ? 'sent_off' : 'sent_on' });
        queryClient.invalidateQueries({ queryKey: ['outage-status'] }).catch(() => undefined);
      } catch (err) {
        const feedback: ReportFeedback = err instanceof ApiError && err.status === 429 ? 'rate_limited' : 'error';
        setFeedbackRec({ locationKey: key, feedback });
      }
    },
    [demoActive, location, offline, queryClient],
  );

  const clearLocalReport = useCallback(async () => {
    setStoredReport(null);
    setFeedbackRec({ locationKey, feedback: 'idle' });
    await kv.removeItem(OUTAGE_LOCAL_REPORT_KEY).catch(() => undefined);
  }, [locationKey]);

  const active = demoActive ? null : activeLocalReport(storedReport, locationKey, nowMs);
  const sameLocation = feedbackRec.locationKey === locationKey;
  return {
    data: demoActive ? null : (query.data ?? null),
    localReport: active?.state ?? null,
    localReportAt: active?.at ?? null,
    feedback: demoActive || !sameLocation ? 'idle' : feedbackRec.feedback,
    canReport,
    report,
    clearLocalReport,
  };
}
