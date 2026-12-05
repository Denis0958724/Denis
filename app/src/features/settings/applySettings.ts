// Applies a Settings draft when the user presses Save (02_ДИЗАЙН.md 6.4б). Local settings are applied at
// once; the only step that can fail is the server subscription for push notifications, and that failure
// is reported with a retry instead of silently dropping the rest.
import type { PushResult, PushSyncParams } from '@/features/notifications/types';

import { normalizeDraft, viewOf, type AppliedSettings, type SettingsDraft } from './draft';
import type { Language, Location, ThemeMode } from './store';

export interface ApplyDeps {
  platform: 'web' | 'native';
  setLocation: (location: Location) => void;
  setNotifyLeadMinutes: (minutes: number) => void;
  setLanguage: (language: Language) => void;
  setThemeMode: (mode: ThemeMode) => void;
  setNotificationsEnabled: (enabled: boolean) => void;
  enablePush: (params: PushSyncParams) => Promise<PushResult>;
  disablePush: () => Promise<void>;
  cancelAllLocalNotifications: () => Promise<void>;
  ensureLocalPermission: () => Promise<string>;
}

/**
 * What failed, in words the notice can show (02_ДИЗАЙН.md 6.4б: the notice names the reason):
 * the server refused the subscription, turning notifications off did not go through, there is no
 * connection, or something else broke while applying the notification change.
 */
export type SaveFailure = 'subscribe' | 'unsubscribe' | 'network' | 'other';

export type ApplyOutcome =
  | { ok: true; notifyStatusKey: string | null }
  | { ok: false; notifyStatusKey: string | null; reason: string; failure: SaveFailure };

const NETWORK_ERROR = /fetch|network|timed? ?out|offline|abort/i;

function failureOf(reason: string, fallback: SaveFailure): SaveFailure {
  return NETWORK_ERROR.test(reason) ? 'network' : fallback;
}

export interface ApplyOptions {
  /** Re-send the push subscription even if nothing in the draft touches it (the retry after a failure). */
  forcePush?: boolean;
}

export async function applySettingsDraft(
  draft: SettingsDraft,
  applied: AppliedSettings,
  deps: ApplyDeps,
  options: ApplyOptions = {},
): Promise<ApplyOutcome> {
  const d = normalizeDraft(draft, applied);
  const view = viewOf(d, applied);

  if (d.location) deps.setLocation(d.location);
  if (d.notifyLeadMinutes !== undefined) deps.setNotifyLeadMinutes(d.notifyLeadMinutes);
  if (d.language) deps.setLanguage(d.language);
  if (d.themeMode) deps.setThemeMode(d.themeMode);

  const wantOn = view.notificationsEnabled;
  const subscriptionChanged =
    d.location !== undefined || d.language !== undefined || d.notifyLeadMinutes !== undefined;
  const touchesPush =
    options.forcePush === true || d.notificationsEnabled !== undefined || (wantOn && subscriptionChanged);
  if (!touchesPush) return { ok: true, notifyStatusKey: null };

  try {
    if (!wantOn) {
      await deps.disablePush();
      await deps.cancelAllLocalNotifications();
      deps.setNotificationsEnabled(false);
      return { ok: true, notifyStatusKey: 'settings.notificationsStatusOff' };
    }
    if (!view.region || !view.queue) {
      deps.setNotificationsEnabled(false);
      return { ok: true, notifyStatusKey: 'settings.notificationsNeedLocation' };
    }
    const params: PushSyncParams = {
      region: view.region,
      queue: view.queue,
      provider: view.provider,
      lang: view.language,
      leadMinutes: view.notifyLeadMinutes,
    };

    if (deps.platform === 'native') {
      const permission = await deps.ensureLocalPermission();
      if (permission === 'denied') {
        deps.setNotificationsEnabled(false);
        return { ok: true, notifyStatusKey: 'settings.notificationsStatusDenied' };
      }
      // Local reminders work without the server, so a failed server subscription is not a save failure here.
      deps.setNotificationsEnabled(true);
      const res = await deps.enablePush(params);
      return {
        ok: true,
        notifyStatusKey:
          res.status === 'subscribed' ? 'settings.notificationsStatusActive' : 'settings.notificationsStatusLocalOnly',
      };
    }

    const res = await deps.enablePush(params);
    switch (res.status) {
      case 'subscribed':
        deps.setNotificationsEnabled(true);
        return { ok: true, notifyStatusKey: 'settings.notificationsStatusWebActive' };
      case 'server_unconfigured':
        deps.setNotificationsEnabled(true);
        return { ok: true, notifyStatusKey: 'settings.notificationsStatusWebPending' };
      case 'denied':
        deps.setNotificationsEnabled(false);
        return { ok: true, notifyStatusKey: 'settings.notificationsStatusDenied' };
      case 'unsupported':
        deps.setNotificationsEnabled(false);
        return { ok: true, notifyStatusKey: 'settings.notificationsStatusUnsupported' };
      default:
        // Turning on failed: stay off. Re-subscribing after a change failed: keep what was on, report it.
        if (d.notificationsEnabled === true) deps.setNotificationsEnabled(false);
        const reason = res.reason ?? 'error';
        return { ok: false, notifyStatusKey: null, reason, failure: failureOf(reason, 'subscribe') };
    }
  } catch (err) {
    if (d.notificationsEnabled === true) deps.setNotificationsEnabled(false);
    const reason = err instanceof Error ? err.message : String(err);
    return { ok: false, notifyStatusKey: null, reason, failure: failureOf(reason, wantOn ? 'other' : 'unsubscribe') };
  }
}
