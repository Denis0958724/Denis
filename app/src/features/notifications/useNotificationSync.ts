import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useRef } from 'react';
import { useTranslation } from 'react-i18next';

import { deviceDisplayName } from '@/features/devices/displayName';
import { usePersonalDevices } from '@/features/devices/readings';
import { useDevices } from '@/features/devices/store';
import { useSchedule } from '@/features/schedule/sync/useSchedule';
import { useSettings } from '@/features/settings/store';
import { useMinuteNow } from '@/features/today/useNow';
import { buildNotificationSchedule, buildPlan, fmtIso } from '@/planner';

import { cancelAllLocalNotifications, syncLocalNotifications } from './localScheduler';
import { subscribeIncomingPush, syncPushSubscription } from './pushManager';

/**
 * Keeps local notifications and push subscription parameters aligned with the active
 * schedule, devices, language, and lead time, and refreshes schedule cache on incoming push.
 */
export function useNotificationSync(): void {
  const queryClient = useQueryClient();
  const { t } = useTranslation();

  const notificationsEnabled = useSettings((s) => s.notificationsEnabled);
  const leadMinutes = useSettings((s) => s.notifyLeadMinutes);
  const language = useSettings((s) => s.language);
  const region = useSettings((s) => s.region);
  const provider = useSettings((s) => s.provider);
  const queue = useSettings((s) => s.queue);

  const storedDevices = useDevices((s) => s.devices);
  // The same personal estimates as the plan on Сьогодні, so reminders match it (T-019).
  const personalDevices = usePersonalDevices(storedDevices, useMinuteNow());
  // Reasons name devices: unnamed ones get their type in the current language (BUG-015).
  const devices = useMemo(
    () => personalDevices.map((d) => ({ ...d, name: deviceDisplayName(d, t) })),
    [personalDevices, t],
  );
  const schedule = useSchedule();
  const { days, response, loading, refreshing } = schedule;
  const wasEnabled = useRef(notificationsEnabled);

  useEffect(() => {
    return subscribeIncomingPush(() => {
      queryClient.invalidateQueries({ queryKey: ['schedule'] }).catch(() => undefined);
    });
  }, [queryClient]);

  useEffect(() => {
    if (!notificationsEnabled) {
      if (wasEnabled.current) {
        wasEnabled.current = false;
        cancelAllLocalNotifications().catch(() => undefined);
      }
      return;
    }
    wasEnabled.current = true;

    if (days.length === 0) {
      // Empty also while the cache is being read at start: cancel only when it is really known that
      // there is no schedule, otherwise closing the app early would lose the reminders (T-014 review).
      if (!loading && !refreshing) cancelAllLocalNotifications().catch(() => undefined);
      return;
    }

    const nowIso = fmtIso(Date.now());
    try {
      const plan = buildPlan({
        now: nowIso,
        horizonHours: 48,
        days,
        powerNow: 'unknown',
        outageConfirmed: false,
        risk: 'low',
        devices,
        prefs: { leadMinutes },
      });
      const planned = buildNotificationSchedule({
        now: nowIso,
        days,
        plan,
        devices,
        prefs: { leadMinutes },
      });
      syncLocalNotifications(planned, t).catch(() => undefined);
    } catch {
      // Never crash the UI if schedule inputs cannot produce a plan.
    }
  }, [notificationsEnabled, days, loading, refreshing, response?.version_hash, devices, leadMinutes, language, t]);

  useEffect(() => {
    if (!notificationsEnabled || !region || !queue) return;
    syncPushSubscription({
      region,
      queue,
      provider,
      lang: language,
      leadMinutes,
    }).catch(() => undefined);
  }, [notificationsEnabled, region, provider, queue, language, leadMinutes]);
}
