import Constants from 'expo-constants';
import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';

import { api, ApiError } from '@/api/client';
import type { PushTarget } from '@/api/types';
import { kyivDate } from '@/planner/time';
import { kv } from '@/storage/kv';

import { ensureLocalNotificationPermission } from './localScheduler';
import { loadPushState, PUSH_TARGET_KV_KEY, savePushState } from './storage';
import type { PushResult, PushSyncParams } from './types';

export type { PushResult, PushSyncParams } from './types';

const LOCAL_KINDS = new Set(['before_off', 'charge', 'power_back']);

function makeSyncKey(params: PushSyncParams, token: string, dayKey: string): string {
  return JSON.stringify([
    token,
    params.region,
    params.provider ?? null,
    params.queue,
    params.lang,
    params.leadMinutes,
    dayKey,
  ]);
}

function getEasProjectId(): string | null {
  const extraProjectId = (Constants.expoConfig?.extra as { eas?: { projectId?: unknown } } | undefined)
    ?.eas?.projectId;
  if (typeof extraProjectId === 'string' && extraProjectId.length > 0) {
    return extraProjectId;
  }
  const easProjectId = Constants.easConfig?.projectId;
  if (typeof easProjectId === 'string' && easProjectId.length > 0) {
    return easProjectId;
  }
  return null;
}

export async function enablePush(
  params: PushSyncParams,
  nowMs: number = Date.now(),
): Promise<PushResult> {
  const permission = await ensureLocalNotificationPermission();
  if (permission !== 'granted') {
    return { status: 'denied' };
  }

  if (!Device.isDevice) {
    return { status: 'unsupported', reason: 'not_physical_device' };
  }

  const projectId = getEasProjectId();
  if (!projectId) {
    return { status: 'server_unconfigured', reason: 'missing_eas_project_id' };
  }

  try {
    const tokenRes = await Notifications.getExpoPushTokenAsync({ projectId });
    const target: PushTarget = { kind: 'expo', token: tokenRes.data };
    await api.subscribePush({
      ...target,
      region: params.region,
      queue: params.queue,
      provider: params.provider ?? null,
      lang: params.lang,
      lead_minutes: params.leadMinutes,
    });
    await savePushState({
      target,
      syncKey: makeSyncKey(params, tokenRes.data, kyivDate(nowMs)),
    });
    return { status: 'subscribed', target };
  } catch (err) {
    if (err instanceof ApiError && err.status === 503) {
      return { status: 'server_unconfigured', reason: err.code };
    }
    return { status: 'error', reason: err instanceof Error ? err.message : String(err) };
  }
}

export async function syncPushSubscription(
  params: PushSyncParams,
  nowMs: number = Date.now(),
): Promise<PushResult | null> {
  const saved = await loadPushState();
  if (!saved || saved.target.kind !== 'expo' || !saved.target.token) {
    return null;
  }
  const nextSyncKey = makeSyncKey(params, saved.target.token, kyivDate(nowMs));
  if (saved.syncKey === nextSyncKey) {
    return { status: 'subscribed', target: saved.target };
  }
  try {
    await api.subscribePush({
      ...saved.target,
      region: params.region,
      queue: params.queue,
      provider: params.provider ?? null,
      lang: params.lang,
      lead_minutes: params.leadMinutes,
    });
    await savePushState({ target: saved.target, syncKey: nextSyncKey });
    return { status: 'subscribed', target: saved.target };
  } catch (err) {
    return { status: 'error', reason: err instanceof Error ? err.message : String(err) };
  }
}

export async function disablePush(): Promise<void> {
  const saved = await loadPushState();
  if (saved) {
    await api.unsubscribePush(saved.target).catch(() => undefined);
    await kv.removeItem(PUSH_TARGET_KV_KEY).catch(() => undefined);
  }
}

export function subscribeIncomingPush(onUpdate: () => void): () => void {
  const isRemotePush = (notification: Notifications.Notification): boolean => {
    const kind = notification.request?.content?.data?.kind;
    return typeof kind !== 'string' || !LOCAL_KINDS.has(kind);
  };
  const sub1 = Notifications.addNotificationReceivedListener((notification) => {
    if (isRemotePush(notification)) {
      onUpdate();
    }
  });
  const sub2 = Notifications.addNotificationResponseReceivedListener((response) => {
    if (isRemotePush(response.notification)) {
      onUpdate();
    }
  });
  return () => {
    sub1.remove();
    sub2.remove();
  };
}
