import type { TFunction } from 'i18next';

import type { PlannedNotification } from '@/planner/notifications';

/** Formats a PlannedNotification into title and body text using i18n translations. */
export function formatPlannedNotification(
  item: PlannedNotification,
  t: TFunction,
): { title: string; body: string } {
  const title = t(item.titleKey, item.params);
  const mainBody = t(item.bodyKey, item.params);
  if (!item.extraKey) {
    return { title, body: mainBody };
  }
  const extra = t(item.extraKey, item.params);
  const body = extra ? `${mainBody} ${extra}`.trim() : mainBody;
  return { title, body };
}

/** Converts a base64url VAPID public key string into a Uint8Array backed by an ArrayBuffer. */
export function urlBase64ToUint8Array(base64Url: string): Uint8Array<ArrayBuffer> {
  const padded = `${base64Url}${'='.repeat((4 - (base64Url.length % 4)) % 4)}`;
  const base64 = padded.replace(/-/g, '+').replace(/_/g, '/');
  const raw =
    typeof atob === 'function'
      ? atob(base64)
      : Buffer.from(base64, 'base64').toString('binary');
  const buffer = new ArrayBuffer(raw.length);
  const bytes = new Uint8Array(buffer);
  for (let i = 0; i < raw.length; i += 1) {
    bytes[i] = raw.charCodeAt(i);
  }
  return bytes;
}
