import { api, ApiError } from '@/api/client';
import type { PushTarget } from '@/api/types';
import { kyivDate } from '@/planner/time';
import { kv } from '@/storage/kv';

import { urlBase64ToUint8Array } from './format';
import { loadPushState, PUSH_TARGET_KV_KEY, savePushState } from './storage';
import type { PushResult, PushSyncParams } from './types';

export type { PushResult, PushSyncParams } from './types';

function makeSyncKey(params: PushSyncParams, endpoint: string, dayKey: string): string {
  return JSON.stringify([
    endpoint,
    params.region,
    params.provider ?? null,
    params.queue,
    params.lang,
    params.leadMinutes,
    dayKey,
  ]);
}

function isWebPushSupported(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof navigator !== 'undefined' &&
    'Notification' in window &&
    'serviceWorker' in navigator &&
    'PushManager' in window
  );
}

function toPushTarget(sub: PushSubscription): PushTarget | null {
  const json = typeof sub.toJSON === 'function' ? sub.toJSON() : null;
  const endpoint = json?.endpoint ?? sub.endpoint;
  const p256dh = json?.keys?.p256dh;
  const auth = json?.keys?.auth;
  if (!endpoint || !p256dh || !auth) return null;
  return {
    kind: 'webpush',
    subscription: {
      endpoint,
      keys: { p256dh, auth },
    },
  };
}

export async function enablePush(
  params: PushSyncParams,
  nowMs: number = Date.now(),
): Promise<PushResult> {
  if (!isWebPushSupported()) {
    return { status: 'unsupported' };
  }

  let permission: NotificationPermission = Notification.permission;
  if (permission === 'default') {
    permission = await Notification.requestPermission();
  }
  if (permission !== 'granted') {
    return { status: 'denied' };
  }

  let publicKey: string;
  try {
    const vapid = await api.vapidKey();
    publicKey = vapid.public_key;
  } catch (err) {
    if (
      err instanceof ApiError &&
      (err.status === 503 || err.code === 'web_push_not_configured')
    ) {
      return { status: 'server_unconfigured', reason: err.code };
    }
    return { status: 'error', reason: err instanceof Error ? err.message : String(err) };
  }

  // The browser's own push subscription comes first and can fail on the browser side: Chrome has no
  // Push API in incognito windows, and some browsers switch the push service off. That is not the
  // server refusing anything, so it is reported as "this browser does not support push" (T-120).
  let subscription: PushSubscription;
  try {
    const registration = await navigator.serviceWorker.ready;
    subscription =
      (await registration.pushManager.getSubscription()) ??
      (await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(publicKey),
      }));
  } catch (err) {
    return { status: 'unsupported', reason: err instanceof Error ? err.message : String(err) };
  }

  try {
    const target = toPushTarget(subscription);
    if (!target || !target.subscription) {
      return { status: 'error', reason: 'invalid_subscription' };
    }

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
      syncKey: makeSyncKey(params, target.subscription.endpoint, kyivDate(nowMs)),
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
  if (!isWebPushSupported() || Notification.permission !== 'granted') {
    return null;
  }

  let target: PushTarget | null = null;
  try {
    const registration = await navigator.serviceWorker.ready;
    const subscription = await registration.pushManager.getSubscription();
    if (subscription) {
      target = toPushTarget(subscription);
    }
  } catch {
    target = null;
  }

  if (!target || target.kind !== 'webpush' || !target.subscription) {
    return null;
  }

  const saved = await loadPushState();
  const nextSyncKey = makeSyncKey(params, target.subscription.endpoint, kyivDate(nowMs));
  if (saved?.syncKey === nextSyncKey) {
    return { status: 'subscribed', target };
  }

  try {
    await api.subscribePush({
      ...target,
      region: params.region,
      queue: params.queue,
      provider: params.provider ?? null,
      lang: params.lang,
      lead_minutes: params.leadMinutes,
    });
    await savePushState({ target, syncKey: nextSyncKey });
    return { status: 'subscribed', target };
  } catch (err) {
    return { status: 'error', reason: err instanceof Error ? err.message : String(err) };
  }
}

export async function disablePush(): Promise<void> {
  const saved = await loadPushState();
  let target = saved?.target ?? null;

  if (typeof navigator !== 'undefined' && 'serviceWorker' in navigator) {
    try {
      const registration = await navigator.serviceWorker.ready;
      const sub = await registration.pushManager?.getSubscription();
      if (sub) {
        target = target ?? toPushTarget(sub);
        await sub.unsubscribe().catch(() => undefined);
      }
    } catch {
      // Ignore SW errors during cleanup.
    }
  }

  if (target) {
    await api.unsubscribePush(target).catch(() => undefined);
  }
  await kv.removeItem(PUSH_TARGET_KV_KEY).catch(() => undefined);
}

export function subscribeIncomingPush(onUpdate: () => void): () => void {
  if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) {
    return () => undefined;
  }
  const handler = (event: MessageEvent) => {
    if (event.data && event.data.type === 'PUSH_SCHEDULE_UPDATE') {
      onUpdate();
    }
  };
  navigator.serviceWorker.addEventListener('message', handler);
  return () => {
    navigator.serviceWorker.removeEventListener('message', handler);
  };
}
