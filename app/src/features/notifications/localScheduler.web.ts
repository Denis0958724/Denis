import type { TFunction } from 'i18next';

import type { PlannedNotification } from '@/planner/notifications';

import { saveScheduledState } from './storage';
import type { LocalPermissionStatus, LocalSyncResult } from './types';

export type { LocalPermissionStatus, LocalSyncResult } from './types';

export async function getLocalNotificationPermission(): Promise<LocalPermissionStatus> {
  return 'unsupported';
}

export async function ensureLocalNotificationPermission(): Promise<LocalPermissionStatus> {
  return 'unsupported';
}

/**
 * Web browsers do not reliably fire pre-scheduled local notifications when the page is closed;
 * background notifications on the web rely on server Web Push.
 */
export async function syncLocalNotifications(
  _next: PlannedNotification[],
  _t: TFunction,
  _nowMs?: number,
): Promise<LocalSyncResult> {
  return { supported: false, cancelled: 0, scheduled: 0 };
}

export async function cancelAllLocalNotifications(): Promise<void> {
  await saveScheduledState({ items: [], nativeIds: {} }).catch(() => undefined);
}
