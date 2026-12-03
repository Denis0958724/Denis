import type { PushTarget } from '@/api/types';
import type { PlannedNotification } from '@/planner/notifications';
import { kv } from '@/storage/kv';

export const SCHEDULED_KV_KEY = 'notifications.scheduled.v1';
export const PUSH_TARGET_KV_KEY = 'notifications.push-target.v1';

export interface ScheduledNotificationsState {
  items: PlannedNotification[];
  /** Map from deterministic PlannedNotification.id -> native OS identifier. */
  nativeIds: Record<string, string>;
}

export interface StoredPushState {
  target: PushTarget;
  syncKey: string;
}

const EMPTY_SCHEDULED: ScheduledNotificationsState = { items: [], nativeIds: {} };

export async function loadScheduledState(store = kv): Promise<ScheduledNotificationsState> {
  try {
    const raw = await store.getItem(SCHEDULED_KV_KEY);
    if (!raw) return EMPTY_SCHEDULED;
    const parsed = JSON.parse(raw) as Partial<ScheduledNotificationsState>;
    const items = Array.isArray(parsed.items) ? parsed.items : [];
    const nativeIds =
      parsed.nativeIds && typeof parsed.nativeIds === 'object' ? parsed.nativeIds : {};
    return { items, nativeIds };
  } catch {
    return EMPTY_SCHEDULED;
  }
}

export async function saveScheduledState(
  state: ScheduledNotificationsState,
  store = kv,
): Promise<void> {
  await store.setItem(SCHEDULED_KV_KEY, JSON.stringify(state));
}

export async function loadPushState(store = kv): Promise<StoredPushState | null> {
  try {
    const raw = await store.getItem(PUSH_TARGET_KV_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<StoredPushState>;
    if (!parsed.target || typeof parsed.syncKey !== 'string') return null;
    return { target: parsed.target, syncKey: parsed.syncKey };
  } catch {
    return null;
  }
}

export async function savePushState(state: StoredPushState, store = kv): Promise<void> {
  await store.setItem(PUSH_TARGET_KV_KEY, JSON.stringify(state));
}

export async function clearNotificationStorage(store = kv): Promise<void> {
  await store.removeItem(SCHEDULED_KV_KEY).catch(() => undefined);
  await store.removeItem(PUSH_TARGET_KV_KEY).catch(() => undefined);
}
