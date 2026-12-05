import * as Notifications from 'expo-notifications';
import { createInstance } from 'i18next';

import { api, ApiError } from '@/api/client';
import type { Device, ScheduleDay } from '@/domain/types';
import { deviceDisplayName } from '@/features/devices/displayName';
import { clearAllUserData } from '@/features/settings/clearAllData';
import { useSettings } from '@/features/settings/store';
import en from '@/../locales/en.json';
import uk from '@/../locales/uk.json';
import { buildNotificationSchedule, buildPlan } from '@/planner';
import type { PlannedNotification } from '@/planner/notifications';
import { kv } from '@/storage/kv';

import { formatPlannedNotification, urlBase64ToUint8Array } from '../format';
import { cancelAllLocalNotifications, syncLocalNotifications } from '../localScheduler';
/* eslint-disable import/no-duplicates */
import {
  subscribeIncomingPush as subscribeNativeIncomingPush,
} from '../pushManager';
import {
  disablePush as disableWebPush,
  enablePush as enableWebPush,
  subscribeIncomingPush as subscribeWebIncomingPush,
  syncPushSubscription as syncWebPushSubscription,
} from '../pushManager.web';
/* eslint-enable import/no-duplicates */
import {
  loadPushState,
  loadScheduledState,
  PUSH_TARGET_KV_KEY,
  savePushState,
  SCHEDULED_KV_KEY,
} from '../storage';

jest.mock('@/storage/kv', () => {
  const mem = new Map<string, string>();
  return {
    kv: {
      getItem: jest.fn(async (k: string) => mem.get(k) ?? null),
      setItem: jest.fn(async (k: string, v: string) => {
        mem.set(k, v);
      }),
      removeItem: jest.fn(async (k: string) => {
        mem.delete(k);
      }),
      __clear: () => mem.clear(),
    },
  };
});

jest.mock('expo-notifications', () => {
  let seq = 0;
  return {
    AndroidImportance: { DEFAULT: 3 },
    IosAuthorizationStatus: { PROVISIONAL: 3 },
    SchedulableTriggerInputTypes: { DATE: 'date' },
    setNotificationHandler: jest.fn(),
    setNotificationChannelAsync: jest.fn(async () => null),
    getPermissionsAsync: jest.fn(async () => ({
      granted: true,
      status: 'granted',
      canAskAgain: true,
      expires: 'never',
    })),
    requestPermissionsAsync: jest.fn(async () => ({
      granted: true,
      status: 'granted',
      canAskAgain: true,
      expires: 'never',
    })),
    scheduleNotificationAsync: jest.fn(async () => {
      seq += 1;
      return `native-${seq}`;
    }),
    cancelScheduledNotificationAsync: jest.fn(async () => undefined),
    cancelAllScheduledNotificationsAsync: jest.fn(async () => undefined),
    getExpoPushTokenAsync: jest.fn(async () => ({ data: 'ExponentPushToken[test]' })),
    addNotificationReceivedListener: jest.fn(() => ({ remove: jest.fn() })),
    addNotificationResponseReceivedListener: jest.fn(() => ({ remove: jest.fn() })),
  };
});

const EMOJI_RE = /\p{Extended_Pictographic}/u;
const FORBIDDEN_RE = /\b(AI|GPT|Claude|Gemini|LLM|ML|smart|magic|ШІ|ІІ|розумн|магі)\b/i;

function makeSampleDay(date: string, overrides?: Partial<ScheduleDay>): ScheduleDay {
  return {
    region: 'kyiv-city',
    provider: 'dtek-kyiv',
    queue: '1.1',
    date,
    status: 'schedule',
    slots: [
      { start: '00:00', end: '12:00', state: 'on' },
      { start: '12:00', end: '14:00', state: 'off' },
      { start: '14:00', end: '20:00', state: 'on' },
      { start: '20:00', end: '24:00', state: 'maybe' },
    ],
    source_url: 'https://example.test/schedule',
    fetched_at: `${date}T08:00:00+02:00`,
    version_hash: 'sha256:abc',
    kind: 'official',
    ...overrides,
  };
}

const SAMPLE_DEVICES: Device[] = [
  {
    id: 'd_pb',
    name: 'Павербанк Baseus',
    kind: 'powerbank',
    priority: 1,
    capacityWh: 74,
    level: 0.4,
    levelAt: '2026-12-03T09:00:00+02:00',
    levelSource: 'manual',
    chargeInputW: 20,
    outputW: 20,
    drawW: 0,
    poweredBy: null,
  },
  {
    id: 'd_router',
    name: 'Роутер',
    kind: 'router',
    priority: 1,
    capacityWh: null,
    level: 1,
    levelAt: '2026-12-03T09:00:00+02:00',
    levelSource: 'manual',
    chargeInputW: 0,
    drawW: 10,
    poweredBy: 'd_pb',
  },
];

describe('formatPlannedNotification', () => {
  it('formats real planner notifications in uk and en without missing keys or forbidden words', async () => {
    const i18nUk = createInstance();
    await i18nUk.init({ lng: 'uk', resources: { uk: { translation: uk } }, interpolation: { escapeValue: false } });
    const i18nEn = createInstance();
    await i18nEn.init({ lng: 'en', resources: { en: { translation: en } }, interpolation: { escapeValue: false } });

    const nowIso = '2026-12-03T09:00:00+02:00';
    const days = [makeSampleDay('2026-12-03')];
    const plan = buildPlan({
      now: nowIso,
      horizonHours: 48,
      days,
      powerNow: 'on',
      outageConfirmed: false,
      risk: 'low',
      devices: SAMPLE_DEVICES,
      prefs: { leadMinutes: 30 },
    });
    const planned = buildNotificationSchedule({
      now: nowIso,
      days,
      plan,
      devices: SAMPLE_DEVICES,
      prefs: { leadMinutes: 30 },
    });

    const kinds = new Set(planned.map((item) => item.kind));
    expect(kinds.has('before_off')).toBe(true);
    expect(kinds.has('charge')).toBe(true);

    // Without devices needing charge at 14:00, planner emits power_back at 14:00
    const emptyPlan = buildPlan({
      now: nowIso,
      horizonHours: 48,
      days,
      powerNow: 'on',
      outageConfirmed: false,
      risk: 'low',
      devices: [],
      prefs: { leadMinutes: 30 },
    });
    const plannedNoDevices = buildNotificationSchedule({
      now: nowIso,
      days,
      plan: emptyPlan,
      devices: [],
      prefs: { leadMinutes: 30 },
    });
    expect(plannedNoDevices.some((item) => item.kind === 'power_back')).toBe(true);

    for (const item of [...planned, ...plannedNoDevices]) {
      for (const tFn of [i18nUk.t.bind(i18nUk), i18nEn.t.bind(i18nEn)]) {
        const { title, body } = formatPlannedNotification(item, tFn);
        expect(title.length).toBeGreaterThan(0);
        expect(body.length).toBeGreaterThan(0);
        expect(title).not.toContain('notify.');
        expect(body).not.toContain('notify.');
        expect(title).not.toContain('{{');
        expect(body).not.toContain('{{');
        expect(EMOJI_RE.test(title)).toBe(false);
        expect(EMOJI_RE.test(body)).toBe(false);
        expect(FORBIDDEN_RE.test(title)).toBe(false);
        expect(FORBIDDEN_RE.test(body)).toBe(false);
      }
    }

    const beforeOff = planned.find((p) => p.kind === 'before_off' && p.extraKey);
    expect(beforeOff).toBeDefined();
    if (beforeOff) {
      const formattedUk = formatPlannedNotification(beforeOff, i18nUk.t.bind(i18nUk));
      expect(formattedUk.body).toContain('Павербанк Baseus');
      expect(formattedUk.body).toContain('12:00');
    }

    // BUG-015: unnamed type-named devices saved in uk ("Павербанк", "Роутер") translate to English when mapped with deviceDisplayName
    const unnamedDevices: Device[] = [
      { ...SAMPLE_DEVICES[0], name: 'Павербанк' },
      { ...SAMPLE_DEVICES[1], name: 'Роутер' },
    ];
    const mappedEn = unnamedDevices.map((d) => ({ ...d, name: deviceDisplayName(d, i18nEn.t.bind(i18nEn)) }));
    const planEn = buildPlan({
      now: nowIso,
      horizonHours: 48,
      days,
      powerNow: 'on',
      outageConfirmed: false,
      risk: 'low',
      devices: mappedEn,
      prefs: { leadMinutes: 30 },
    });
    const plannedEn = buildNotificationSchedule({
      now: nowIso,
      days,
      plan: planEn,
      devices: mappedEn,
      prefs: { leadMinutes: 30 },
    });
    const chargeEn = plannedEn.find((p) => p.kind === 'charge');
    expect(chargeEn).toBeDefined();
    if (chargeEn) {
      const formattedEn = formatPlannedNotification(chargeEn, i18nEn.t.bind(i18nEn));
      expect(formattedEn.body).toContain('Power bank');
      expect(formattedEn.body).not.toContain('Павербанк');
    }
  });
});

describe('urlBase64ToUint8Array', () => {
  it('decodes base64url VAPID public key into an ArrayBuffer-backed Uint8Array', () => {
    const encoded = 'SGVsbG8td29ybGQ_'; // "Hello-world?" in base64url without padding
    const bytes = urlBase64ToUint8Array(encoded);
    expect(bytes).toBeInstanceOf(Uint8Array);
    expect(bytes.buffer).toBeInstanceOf(ArrayBuffer);
    expect(Buffer.from(bytes).toString('utf8')).toBe('Hello-world?');
  });
});

describe('native local notifications reconciliation', () => {
  const mockKv = kv as unknown as { __clear: () => void };

  beforeEach(() => {
    mockKv.__clear();
    jest.clearAllMocks();
  });

  it('schedules future notifications, reconciles deltas on change, and cancels all on disable', async () => {
    const t = jest.fn((key: string, params?: Record<string, unknown>) => `${key}:${JSON.stringify(params ?? {})}`);
    const nowMs = Date.parse('2026-12-03T10:00:00+02:00');

    const firstBatch: PlannedNotification[] = [
      {
        id: 'before_off:2026-12-03T12:00:00+02:00',
        kind: 'before_off',
        at: '2026-12-03T11:30:00+02:00',
        titleKey: 'notify.beforeOff.title',
        bodyKey: 'notify.beforeOff.body',
        params: { minutes: 30, time: '12:00', until: '14:00' },
      },
      {
        id: 'power_back:2026-12-03T14:00:00+02:00',
        kind: 'power_back',
        at: '2026-12-03T14:00:00+02:00',
        titleKey: 'notify.powerBack.title',
        bodyKey: 'notify.powerBack.body',
        params: { time: '14:00' },
      },
    ];

    const res1 = await syncLocalNotifications(firstBatch, t as never, nowMs);
    expect(res1).toEqual({ supported: true, cancelled: 0, scheduled: 2 });
    expect(Notifications.scheduleNotificationAsync).toHaveBeenCalledTimes(2);

    const saved1 = await loadScheduledState();
    expect(Object.keys(saved1.nativeIds)).toHaveLength(2);
    const oldPowerBackOsId = saved1.nativeIds['power_back:2026-12-03T14:00:00+02:00'];

    // Update: keep before_off unchanged, remove 14:00 power_back, add 15:00 power_back
    const secondBatch: PlannedNotification[] = [
      firstBatch[0],
      {
        id: 'power_back:2026-12-03T15:00:00+02:00',
        kind: 'power_back',
        at: '2026-12-03T15:00:00+02:00',
        titleKey: 'notify.powerBack.title',
        bodyKey: 'notify.powerBack.body',
        params: { time: '15:00' },
      },
    ];

    const res2 = await syncLocalNotifications(secondBatch, t as never, nowMs);
    expect(res2).toEqual({ supported: true, cancelled: 1, scheduled: 1 });
    expect(Notifications.cancelScheduledNotificationAsync).toHaveBeenCalledWith(oldPowerBackOsId);
    expect(Notifications.scheduleNotificationAsync).toHaveBeenCalledTimes(3);

    await cancelAllLocalNotifications();
    expect(Notifications.cancelAllScheduledNotificationsAsync).toHaveBeenCalledTimes(1);
    const afterClear = await loadScheduledState();
    expect(afterClear).toEqual({ items: [], nativeIds: {} });
  });
});

describe('web push manager', () => {
  const mockKv = kv as unknown as { __clear: () => void };
  const origWindow = globalThis.window;
  const origNavigator = globalThis.navigator;
  const origNotification = (globalThis as { Notification?: unknown }).Notification;
  const origPushManager = (globalThis as { PushManager?: unknown }).PushManager;

  let permissionState: NotificationPermission = 'default';
  let currentSub: {
    endpoint: string;
    toJSON: () => { endpoint: string; keys: { p256dh: string; auth: string } };
    unsubscribe: jest.Mock<Promise<boolean>, []>;
  } | null = null;
  let swListeners: Set<(event: MessageEvent) => void>;

  beforeEach(() => {
    mockKv.__clear();
    jest.restoreAllMocks();
    permissionState = 'default';
    swListeners = new Set();
    currentSub = {
      endpoint: 'https://fcm.googleapis.com/fcm/send/abc1234567890abcdef',
      toJSON: () => ({
        endpoint: 'https://fcm.googleapis.com/fcm/send/abc1234567890abcdef',
        keys: { p256dh: 'BTestKeyP256dh12345', auth: 'TestAuth1234' },
      }),
      unsubscribe: jest.fn(async () => {
        currentSub = null;
        return true;
      }),
    };

    const swMock = {
      ready: Promise.resolve({
        pushManager: {
          getSubscription: jest.fn(async () => currentSub),
          subscribe: jest.fn(async () => currentSub),
        },
      }),
      addEventListener: jest.fn((type: string, cb: (e: MessageEvent) => void) => {
        if (type === 'message') swListeners.add(cb);
      }),
      removeEventListener: jest.fn((type: string, cb: (e: MessageEvent) => void) => {
        if (type === 'message') swListeners.delete(cb);
      }),
    };

    Object.defineProperty(globalThis, 'PushManager', { value: function PushManager() {}, configurable: true });
    Object.defineProperty(globalThis, 'Notification', {
      value: {
        get permission() {
          return permissionState;
        },
        requestPermission: jest.fn(async () => {
          permissionState = 'granted';
          return permissionState;
        }),
      },
      configurable: true,
    });
    Object.defineProperty(globalThis, 'navigator', {
      value: { serviceWorker: swMock },
      configurable: true,
    });
    Object.defineProperty(globalThis, 'window', {
      value: globalThis,
      configurable: true,
    });
  });

  afterAll(() => {
    Object.defineProperty(globalThis, 'window', { value: origWindow, configurable: true });
    Object.defineProperty(globalThis, 'navigator', { value: origNavigator, configurable: true });
    Object.defineProperty(globalThis, 'Notification', { value: origNotification, configurable: true });
    Object.defineProperty(globalThis, 'PushManager', { value: origPushManager, configurable: true });
  });

  it('subscribes, deduplicates re-sync, re-syncs on param change, handles incoming push, and unsubscribes', async () => {
    // Use standard unpadded base64url VAPID public key (16 bytes)
    const vapidSpy = jest.spyOn(api, 'vapidKey').mockResolvedValue({
      public_key: 'AQIDBAUGBwgJCgsMDQ4PEA',
      updated_at: '2026-12-03T07:00:00Z',
    });
    const subSpy = jest.spyOn(api, 'subscribePush').mockResolvedValue(undefined);
    const unsubSpy = jest.spyOn(api, 'unsubscribePush').mockResolvedValue(undefined);

    const day1Ms = Date.parse('2026-12-03T10:00:00+02:00');
    const day2Ms = Date.parse('2026-12-04T09:00:00+02:00');

    const res = await enableWebPush(
      {
        region: 'kyiv-city',
        queue: '19.1',
        provider: 'dtek-kyiv',
        lang: 'uk',
        leadMinutes: 30,
      },
      day1Ms,
    );
    expect(res.status).toBe('subscribed');
    expect(vapidSpy).toHaveBeenCalledTimes(1);
    expect(subSpy).toHaveBeenCalledTimes(1);
    expect(await loadPushState()).not.toBeNull();

    // Re-sync with identical params on same Kyiv day -> no extra POST
    const dup = await syncWebPushSubscription(
      {
        region: 'kyiv-city',
        queue: '19.1',
        provider: 'dtek-kyiv',
        lang: 'uk',
        leadMinutes: 30,
      },
      day1Ms + 60_000,
    );
    expect(dup?.status).toBe('subscribed');
    expect(subSpy).toHaveBeenCalledTimes(1);

    // BUG-017: Re-sync on the next Kyiv day with identical params -> re-subscribes once per day
    const nextDay = await syncWebPushSubscription(
      {
        region: 'kyiv-city',
        queue: '19.1',
        provider: 'dtek-kyiv',
        lang: 'uk',
        leadMinutes: 30,
      },
      day2Ms,
    );
    expect(nextDay?.status).toBe('subscribed');
    expect(subSpy).toHaveBeenCalledTimes(2);

    // Re-sync with changed leadMinutes -> sends updated subscription
    const updated = await syncWebPushSubscription(
      {
        region: 'kyiv-city',
        queue: '19.1',
        provider: 'dtek-kyiv',
        lang: 'uk',
        leadMinutes: 15,
      },
      day2Ms + 60_000,
    );
    expect(updated?.status).toBe('subscribed');
    expect(subSpy).toHaveBeenCalledTimes(3);
    expect(subSpy).toHaveBeenLastCalledWith(
      expect.objectContaining({ lang: 'uk', lead_minutes: 15, queue: '19.1' }),
    );

    // Incoming SW message triggers callback
    const onUpdate = jest.fn();
    const stop = subscribeWebIncomingPush(onUpdate);
    for (const cb of swListeners) {
      cb({ data: { type: 'OTHER' } } as MessageEvent);
      cb({ data: { type: 'PUSH_SCHEDULE_UPDATE' } } as MessageEvent);
    }
    expect(onUpdate).toHaveBeenCalledTimes(1);
    stop();
    expect(swListeners.size).toBe(0);

    // Disable unsubscribes browser sub, calls DELETE /push/subscribe, clears KV
    await disableWebPush();
    expect(unsubSpy).toHaveBeenCalledTimes(1);
    expect(await loadPushState()).toBeNull();
  });

  it('returns server_unconfigured on 503 web_push_not_configured', async () => {
    jest.spyOn(api, 'vapidKey').mockRejectedValue(
      new ApiError(503, 'web_push_not_configured', 'not configured'),
    );
    const res = await enableWebPush({
      region: 'kyiv-city',
      queue: '19.1',
      lang: 'uk',
      leadMinutes: 30,
    });
    expect(res).toEqual({ status: 'server_unconfigured', reason: 'web_push_not_configured' });
  });

  it('returns denied when Notification permission is blocked', async () => {
    permissionState = 'denied';
    const res = await enableWebPush({
      region: 'kyiv-city',
      queue: '19.1',
      lang: 'uk',
      leadMinutes: 30,
    });
    expect(res).toEqual({ status: 'denied' });
  });

  it('a browser that cannot create the push subscription is unsupported, not a server refusal (T-120)', async () => {
    jest.spyOn(api, 'vapidKey').mockResolvedValue({ public_key: 'AQIDBAUGBwgJCgsMDQ4PEA', updated_at: '2026-12-05T18:00:00Z' });
    const subSpy = jest.spyOn(api, 'subscribePush').mockResolvedValue(undefined);
    permissionState = 'granted';
    currentSub = null;
    const sw = (globalThis.navigator as unknown as { serviceWorker: { ready: Promise<{ pushManager: { subscribe: jest.Mock } }> } })
      .serviceWorker;
    const registration = await sw.ready;
    registration.pushManager.subscribe.mockRejectedValueOnce(new Error('Registration failed - push service not available'));
    const res = await enableWebPush({ region: 'kyiv-city', queue: '19.1', lang: 'uk', leadMinutes: 30 });
    expect(res).toEqual({ status: 'unsupported', reason: 'Registration failed - push service not available' });
    expect(subSpy).not.toHaveBeenCalled();
  });

  it('a server that refuses the subscription is still an error the user can retry', async () => {
    jest.spyOn(api, 'vapidKey').mockResolvedValue({ public_key: 'AQIDBAUGBwgJCgsMDQ4PEA', updated_at: '2026-12-05T18:00:00Z' });
    jest.spyOn(api, 'subscribePush').mockRejectedValue(new ApiError(500, 'internal', 'boom'));
    permissionState = 'granted';
    const res = await enableWebPush({ region: 'kyiv-city', queue: '19.1', lang: 'uk', leadMinutes: 30 });
    expect(res.status).toBe('error');
  });
});

describe('clearAllUserData notification cleanup', () => {
  const mockKv = kv as unknown as { __clear: () => void };

  beforeEach(() => {
    mockKv.__clear();
    jest.restoreAllMocks();
    jest.clearAllMocks();
  });

  it('resets notificationsEnabled, cancels scheduled alerts, and unsubscribes push', async () => {
    const unsubSpy = jest.spyOn(api, 'unsubscribePush').mockResolvedValue(undefined);
    await savePushState({
      target: { kind: 'expo', token: 'ExponentPushToken[abc12345]' },
      syncKey: 'k1',
    });
    await kv.setItem(SCHEDULED_KV_KEY, JSON.stringify({ items: [], nativeIds: { x: 'native-1' } }));
    useSettings.setState({
      region: 'kyiv-city',
      queue: '19.1',
      notificationsEnabled: true,
      onboarded: true,
    });

    await clearAllUserData();

    expect(useSettings.getState().notificationsEnabled).toBe(false);
    expect(useSettings.getState().onboarded).toBe(false);
    expect(Notifications.cancelAllScheduledNotificationsAsync).toHaveBeenCalledTimes(1);
    expect(unsubSpy).toHaveBeenCalledTimes(1);
    expect(await kv.getItem(PUSH_TARGET_KV_KEY)).toBeNull();
  });
});

describe('native subscribeIncomingPush filtering', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('ignores local reminder kinds and triggers callback on remote push notifications', () => {
    const onUpdate = jest.fn();
    const stop = subscribeNativeIncomingPush(onUpdate);

    const receivedCb = (Notifications.addNotificationReceivedListener as jest.Mock).mock.calls[0][0];
    receivedCb({ request: { content: { data: { kind: 'before_off' } } } });
    receivedCb({ request: { content: { data: { kind: 'charge' } } } });
    expect(onUpdate).toHaveBeenCalledTimes(0);

    receivedCb({ request: { content: { data: { type: 'schedule_changed' } } } });
    expect(onUpdate).toHaveBeenCalledTimes(1);

    const responseCb = (Notifications.addNotificationResponseReceivedListener as jest.Mock).mock.calls[0][0];
    responseCb({ notification: { request: { content: { data: { kind: 'power_back' } } } } });
    expect(onUpdate).toHaveBeenCalledTimes(1);

    responseCb({ notification: { request: { content: { data: {} } } } });
    expect(onUpdate).toHaveBeenCalledTimes(2);

    stop();
  });
});
