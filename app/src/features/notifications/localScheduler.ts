import {
  AndroidImportance,
  cancelAllScheduledNotificationsAsync,
  cancelScheduledNotificationAsync,
  getPermissionsAsync,
  IosAuthorizationStatus,
  requestPermissionsAsync,
  SchedulableTriggerInputTypes,
  scheduleNotificationAsync,
  setNotificationChannelAsync,
  setNotificationHandler,
  type NotificationPermissionsStatus,
} from 'expo-notifications';
import type { TFunction } from 'i18next';
import { Platform } from 'react-native';

import { reconcileNotifications, type PlannedNotification } from '@/planner/notifications';

import { formatPlannedNotification } from './format';
import { loadScheduledState, saveScheduledState } from './storage';
import type { LocalPermissionStatus, LocalSyncResult } from './types';

export type { LocalPermissionStatus, LocalSyncResult } from './types';

const ANDROID_CHANNEL_ID = 'schedule';
let handlerConfigured = false;

function ensureForegroundHandler(): void {
  if (handlerConfigured) return;
  handlerConfigured = true;
  if (typeof setNotificationHandler !== 'function') return;
  setNotificationHandler({
    handleNotification: async () => ({
      shouldPlaySound: false,
      shouldSetBadge: false,
      shouldShowBanner: true,
      shouldShowList: true,
    }),
  });
}

async function ensureAndroidChannel(): Promise<void> {
  if (Platform.OS !== 'android') return;
  if (typeof setNotificationChannelAsync !== 'function') return;
  await setNotificationChannelAsync(ANDROID_CHANNEL_ID, {
    name: 'Schedule alerts',
    importance: AndroidImportance.DEFAULT,
    enableVibrate: true,
    showBadge: false,
  }).catch(() => undefined);
}

function mapPermissionStatus(res: NotificationPermissionsStatus): LocalPermissionStatus {
  if (res.granted || res.ios?.status === IosAuthorizationStatus.PROVISIONAL) {
    return 'granted';
  }
  if (res.status === 'denied' && res.canAskAgain === false) {
    return 'denied';
  }
  return res.status === 'denied' ? 'denied' : 'undetermined';
}

export async function getLocalNotificationPermission(): Promise<LocalPermissionStatus> {
  const current = await getPermissionsAsync();
  return mapPermissionStatus(current);
}

export async function ensureLocalNotificationPermission(): Promise<LocalPermissionStatus> {
  ensureForegroundHandler();
  await ensureAndroidChannel();
  const current = await getPermissionsAsync();
  if (mapPermissionStatus(current) === 'granted') {
    return 'granted';
  }
  const requested = await requestPermissionsAsync({
    ios: {
      allowAlert: true,
      allowBadge: false,
      allowSound: true,
    },
  });
  return mapPermissionStatus(requested);
}

export async function syncLocalNotifications(
  next: PlannedNotification[],
  t: TFunction,
  nowMs: number = Date.now(),
): Promise<LocalSyncResult> {
  ensureForegroundHandler();
  await ensureAndroidChannel();

  const permission = await getLocalNotificationPermission();
  if (permission !== 'granted') {
    return { supported: true, cancelled: 0, scheduled: 0 };
  }

  const saved = await loadScheduledState();
  const { cancel, schedule } = reconcileNotifications(saved.items, next);

  const nextNativeIds: Record<string, string> = { ...saved.nativeIds };
  let cancelled = 0;

  for (const id of cancel) {
    const osId = nextNativeIds[id];
    if (osId) {
      await cancelScheduledNotificationAsync(osId).catch(() => undefined);
      delete nextNativeIds[id];
      cancelled += 1;
    }
  }

  let scheduled = 0;
  for (const item of schedule) {
    const triggerMs = Date.parse(item.at);
    if (!Number.isFinite(triggerMs) || triggerMs <= nowMs + 5_000) {
      continue;
    }
    const { title, body } = formatPlannedNotification(item, t);
    const osId = await scheduleNotificationAsync({
      content: {
        title,
        body,
        data: { id: item.id, kind: item.kind },
      },
      trigger: {
        type: SchedulableTriggerInputTypes.DATE,
        date: new Date(triggerMs),
        ...(Platform.OS === 'android' ? { channelId: ANDROID_CHANNEL_ID } : {}),
      },
    });
    nextNativeIds[item.id] = osId;
    scheduled += 1;
  }

  await saveScheduledState({
    items: next,
    nativeIds: nextNativeIds,
  });

  return { supported: true, cancelled, scheduled };
}

export async function cancelAllLocalNotifications(): Promise<void> {
  const saved = await loadScheduledState();
  for (const osId of Object.values(saved.nativeIds)) {
    await cancelScheduledNotificationAsync(osId).catch(() => undefined);
  }
  await cancelAllScheduledNotificationsAsync().catch(() => undefined);
  await saveScheduledState({ items: [], nativeIds: {} });
}
