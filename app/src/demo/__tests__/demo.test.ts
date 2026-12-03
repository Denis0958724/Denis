import { useDevices } from '@/features/devices/store';
import { useSettings } from '@/features/settings/store';
import { buildPlan } from '@/planner';
import en from '@/../locales/en.json';
import uk from '@/../locales/uk.json';

import {
  DEMO_DEVICES,
  DEMO_LOCATION,
  DEMO_NOW_ISO,
  DEMO_STEPS,
  DEMO_TODAY,
  getDemoHistoryResponse,
  getDemoScheduleResponse,
} from '../fixtures';
import { DEMO_SNAPSHOT_KEY, parseDemoQuery, reconcileDemoFromUrl, useDemoStore } from '../store';
import { kv } from '@/storage/kv';

jest.mock('@/storage/kv', () => {
  const mem = new Map<string, string>();
  return {
    kv: {
      getItem: async (k: string) => mem.get(k) ?? null,
      setItem: async (k: string, v: string) => {
        mem.set(k, v);
      },
      removeItem: async (k: string) => {
        mem.delete(k);
      },
    },
  };
});

const EMOJI_RE = /\p{Extended_Pictographic}/u;
const FORBIDDEN_RE = /\b(AI|GPT|Claude|Gemini|LLM|ML|smart|magic|ШІ|ІІ|розумн|магі)\b/i;

describe('parseDemoQuery', () => {
  it('activates only when demo=1 is present', () => {
    expect(parseDemoQuery('?demo=1')).toBe(true);
    expect(parseDemoQuery('?foo=bar&demo=1')).toBe(true);
    expect(parseDemoQuery('demo=1')).toBe(true);
    expect(parseDemoQuery('?demo=0')).toBe(false);
    expect(parseDemoQuery('')).toBe(false);
    expect(parseDemoQuery(null)).toBe(false);
  });
});

describe('demo fixtures & deterministic planner', () => {
  it('builds deterministic schedule, history, and replans cleanly across steps', () => {
    const normal = getDemoScheduleResponse('normal');
    const changed = getDemoScheduleResponse('changed');
    const emergency = getDemoScheduleResponse('emergency');
    const offline = getDemoScheduleResponse('offline');

    expect(normal.days[0].status).toBe('schedule');
    expect(normal.days[0].previous_slots).toBeUndefined();

    expect(changed.days[0].status).toBe('schedule');
    expect(changed.days[0].changed_at).toBeTruthy();
    expect(changed.days[0].previous_slots).toEqual(normal.days[0].slots);

    expect(emergency.days[0].status).toBe('emergency');
    expect(emergency.days[0].slots).toEqual([]);

    expect(offline.version_hash).toBe(changed.version_hash);

    const historyChanged = getDemoHistoryResponse('changed', DEMO_TODAY);
    expect(historyChanged?.versions.length).toBe(3);

    const normalPlan = buildPlan({
      now: DEMO_NOW_ISO,
      horizonHours: 24,
      days: normal.days,
      powerNow: 'on',
      outageConfirmed: false,
      risk: 'low',
      devices: DEMO_DEVICES,
      prefs: { leadMinutes: 30 },
    });
    const changedPlan = buildPlan({
      now: DEMO_NOW_ISO,
      horizonHours: 24,
      days: changed.days,
      powerNow: 'on',
      outageConfirmed: false,
      risk: 'low',
      devices: DEMO_DEVICES,
      prefs: { leadMinutes: 30 },
    });
    const emergencyPlan = buildPlan({
      now: DEMO_NOW_ISO,
      horizonHours: 24,
      days: emergency.days,
      powerNow: 'off',
      outageConfirmed: true,
      risk: 'high',
      devices: DEMO_DEVICES,
      prefs: { leadMinutes: 30 },
    });

    expect(normalPlan.actions.length).toBeGreaterThan(0);
    expect(changedPlan.actions.length).toBeGreaterThan(0);
    expect(changedPlan.actions).not.toEqual(normalPlan.actions);
    expect(emergencyPlan.mode).toBe('emergency');
  });

  it('contains no emojis or forbidden AI wording in demo locales and device fixtures', () => {
    for (const dict of [uk.demo, en.demo]) {
      for (const value of Object.values(dict)) {
        expect(EMOJI_RE.test(value)).toBe(false);
        expect(FORBIDDEN_RE.test(value)).toBe(false);
      }
    }
    for (const device of DEMO_DEVICES) {
      expect(EMOJI_RE.test(device.name)).toBe(false);
      expect(FORBIDDEN_RE.test(device.name)).toBe(false);
    }
  });
});

describe('useDemoStore lifecycle', () => {
  beforeEach(() => {
    useDemoStore.getState().exit();
    useSettings.getState().resetAllData();
    useDevices.getState().clear();
  });

  it('snapshots and restores real user location and devices when activating and exiting demo', () => {
    useSettings.getState().setLocation({ region: 'lviv', queue: '2.1' });
    useSettings.getState().completeOnboarding();
    useDevices.getState().add({
      id: 'user_1',
      name: 'User UPS',
      kind: 'ups',
      priority: 1,
      capacityWh: 120,
      level: 0.9,
      levelAt: DEMO_NOW_ISO,
      levelSource: 'manual',
      chargeInputW: 40,
    });

    useDemoStore.getState().activate();
    expect(useDemoStore.getState().active).toBe(true);
    expect(useSettings.getState().region).toBe(DEMO_LOCATION.region);
    expect(useSettings.getState().queue).toBe(DEMO_LOCATION.queue);
    expect(useDevices.getState().devices).toHaveLength(DEMO_DEVICES.length);

    for (const step of DEMO_STEPS) {
      useDemoStore.getState().setStep(step);
      expect(useDemoStore.getState().step).toBe(step);
      expect(useDemoStore.getState().pushVisible).toBe(step === 'changed');
    }

    useDemoStore.getState().reset();
    expect(useDemoStore.getState().step).toBe('normal');
    expect(useDemoStore.getState().pushVisible).toBe(false);

    useDemoStore.getState().exit();
    expect(useDemoStore.getState().active).toBe(false);
    expect(useSettings.getState().region).toBe('lviv');
    expect(useSettings.getState().queue).toBe('2.1');
    expect(useDevices.getState().devices).toHaveLength(1);
    expect(useDevices.getState().devices[0].id).toBe('user_1');
  });

  it('persists snapshot in kv and restores user data after reload without clicking exit (BUG-022)', async () => {
    useSettings.getState().setLocation({ region: 'odesa', queue: '4.2' });
    useSettings.getState().setNotifyLeadMinutes(15);
    useSettings.getState().completeOnboarding();
    useDevices.getState().add({
      id: 'real_station',
      name: 'Bluetti AC50B',
      kind: 'power_station',
      priority: 1,
      capacityWh: 448,
      level: 0.81,
      levelAt: DEMO_NOW_ISO,
      levelSource: 'manual',
      chargeInputW: 500,
    });

    // 1. User opens /?demo=1
    await reconcileDemoFromUrl(true);
    expect(useDemoStore.getState().active).toBe(true);
    expect(useSettings.getState().region).toBe(DEMO_LOCATION.region);
    expect(useDevices.getState().devices.map((d) => d.id)).toEqual(DEMO_DEVICES.map((d) => d.id));
    expect(await kv.getItem(DEMO_SNAPSHOT_KEY)).toBeTruthy();

    // 2. Simulate hard reload STILL on /?demo=1 (RAM store reset, kv still has demo data + snapshot)
    useDemoStore.setState({ active: false, savedSnapshot: null });
    await reconcileDemoFromUrl(true);
    expect(useDemoStore.getState().active).toBe(true);
    // Original snapshot must NOT be overwritten by demo fixtures!
    expect(useDemoStore.getState().savedSnapshot?.location?.region).toBe('odesa');
    expect(useDemoStore.getState().savedSnapshot?.devices[0].id).toBe('real_station');

    // 3. Simulate closing tab and reopening / WITHOUT ?demo=1 (never clicked Exit demo)
    useDemoStore.setState({ active: false, savedSnapshot: null });
    const stillDemo = await reconcileDemoFromUrl(false);
    expect(stillDemo).toBe(false);
    expect(useDemoStore.getState().active).toBe(false);
    expect(useSettings.getState().region).toBe('odesa');
    expect(useSettings.getState().queue).toBe('4.2');
    expect(useSettings.getState().notifyLeadMinutes).toBe(15);
    expect(useSettings.getState().onboarded).toBe(true);
    expect(useDevices.getState().devices).toHaveLength(1);
    expect(useDevices.getState().devices[0].id).toBe('real_station');
    expect(await kv.getItem(DEMO_SNAPSHOT_KEY)).toBeNull();
  });

  it('restores un-onboarded state cleanly after reload without exit (BUG-022)', async () => {
    expect(useSettings.getState().onboarded).toBe(false);
    expect(useSettings.getState().region).toBeNull();
    expect(useDevices.getState().devices).toHaveLength(0);

    await reconcileDemoFromUrl(true);
    expect(useSettings.getState().onboarded).toBe(true);
    expect(useDevices.getState().devices.length).toBeGreaterThan(0);

    // Simulate reload to / without clicking Exit demo
    useDemoStore.setState({ active: false, savedSnapshot: null });
    await reconcileDemoFromUrl(false);
    expect(useSettings.getState().onboarded).toBe(false);
    expect(useSettings.getState().region).toBeNull();
    expect(useDevices.getState().devices).toHaveLength(0);
    expect(await kv.getItem(DEMO_SNAPSHOT_KEY)).toBeNull();
  });
});
