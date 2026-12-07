import { DEMO_SNAPSHOT_KEY } from '@/demo/store';
import { useAccount } from '@/features/account/store';
import { useReadings } from '@/features/devices/readings';
import { useDevices } from '@/features/devices/store';
import { cancelAllLocalNotifications } from '@/features/notifications/localScheduler';
import { disablePush } from '@/features/notifications/pushManager';
import { BUILDING_RECHECK_KV_KEY } from '@/features/onboarding/buildingRecheck';
import { useManualSchedules } from '@/features/schedule/manual/store';
import { cacheKey } from '@/features/schedule/sync/cache';
import { useSettings } from '@/features/settings/store';
import { useDoneMarks } from '@/features/today/doneStore';
import { OUTAGE_DEVICE_HASH_KEY, OUTAGE_LOCAL_REPORT_KEY } from '@/features/today/outageState';
import { clearPwaDataCache } from '@/pwa';
import { kv } from '@/storage/kv';

/**
 * Remove user devices, schedule caches, action marks, and location settings from the device.
 * Matches the "How to delete data" section in docs/PRIVACY.md.
 */
export async function clearAllUserData(): Promise<void> {
  const { region, queue, provider } = useSettings.getState();

  useDevices.getState().clear();
  // Level readings for personal estimates (T-019) live only here and go with the devices.
  useReadings.getState().clear();
  useManualSchedules.getState().clear();
  await kv.removeItem('manual-schedules.v1').catch(() => undefined);
  useDoneMarks.setState({ marks: {} });
  await kv.removeItem('plan-done.v2').catch(() => undefined);
  await kv.removeItem(BUILDING_RECHECK_KV_KEY).catch(() => undefined);
  await kv.removeItem(OUTAGE_DEVICE_HASH_KEY).catch(() => undefined);
  await kv.removeItem(OUTAGE_LOCAL_REPORT_KEY).catch(() => undefined);
  await kv.removeItem(DEMO_SNAPSHOT_KEY).catch(() => undefined);

  if (region && queue) {
    await kv.removeItem(cacheKey({ region, queue, provider })).catch(() => undefined);
  }

  if (typeof window !== 'undefined' && window.localStorage) {
    try {
      const toDelete: string[] = [];
      for (let i = 0; i < window.localStorage.length; i += 1) {
        const key = window.localStorage.key(i);
        if (key && key.startsWith('schedule.v1:')) {
          toDelete.push(key);
        }
      }
      for (const key of toDelete) {
        window.localStorage.removeItem(key);
      }
    } catch {
      // Ignore storage access errors in restricted webviews.
    }
  }

  await useAccount.getState().deleteCloudCopyAndSignOut().catch(() => undefined);
  await disablePush().catch(() => undefined);
  await cancelAllLocalNotifications().catch(() => undefined);
  await clearPwaDataCache();
  useSettings.getState().resetAllData();
}
