import { create } from 'zustand';

import type { Device } from '@/domain/types';
import { useDevices } from '@/features/devices/store';
import { useSettings, type Location } from '@/features/settings/store';
import { kv } from '@/storage/kv';

import { DEMO_DEVICES, DEMO_LOCATION, DEMO_NOW_MS, type DemoStep } from './fixtures';

export const DEMO_SNAPSHOT_KEY = 'svitlo:demo_snapshot.v1';

export interface SavedSnapshot {
  onboarded: boolean;
  location: Location | null;
  devices: Device[];
  notifyLeadMinutes?: number;
  notificationsEnabled?: boolean;
}

export interface DemoState {
  active: boolean;
  step: DemoStep;
  panelOpen: boolean;
  pushVisible: boolean;
  nowMs: number;
  savedSnapshot: SavedSnapshot | null;
  activate: (existingSnapshot?: SavedSnapshot | null) => void;
  setStep: (step: DemoStep) => void;
  dismissPush: () => void;
  togglePanel: () => void;
  reset: () => void;
  exit: () => void;
}

export function parseDemoQuery(search: string | null | undefined): boolean {
  if (!search) return false;
  try {
    const query = search.startsWith('?') ? search.slice(1) : search;
    return new URLSearchParams(query).get('demo') === '1';
  } catch {
    return false;
  }
}

export function hasDemoQueryParam(): boolean {
  if (typeof window === 'undefined' || !window.location) return false;
  return parseDemoQuery(window.location.search);
}

export function parseSavedSnapshot(raw: string | null | undefined): SavedSnapshot | null {
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as Partial<SavedSnapshot>;
    if (typeof parsed !== 'object' || parsed === null) return null;
    if (typeof parsed.onboarded !== 'boolean' || !Array.isArray(parsed.devices)) return null;
    const loc = parsed.location;
    const validLoc =
      loc === null ||
      (typeof loc === 'object' && loc !== null && typeof loc.region === 'string' && typeof loc.queue === 'string');
    if (!validLoc) return null;
    return {
      onboarded: parsed.onboarded,
      location: loc ?? null,
      devices: parsed.devices,
      notifyLeadMinutes: typeof parsed.notifyLeadMinutes === 'number' ? parsed.notifyLeadMinutes : undefined,
      notificationsEnabled:
        typeof parsed.notificationsEnabled === 'boolean' ? parsed.notificationsEnabled : undefined,
    };
  } catch {
    return null;
  }
}

function captureCurrentSnapshot(): SavedSnapshot {
  const settings = useSettings.getState();
  const devices = useDevices.getState().devices;
  return {
    onboarded: settings.onboarded,
    location:
      settings.region && settings.queue
        ? {
            region: settings.region,
            queue: settings.queue,
            provider: settings.provider,
            address: settings.address,
            buildingId: settings.buildingId,
          }
        : null,
    devices: devices.map((d) => ({ ...d })),
    notifyLeadMinutes: settings.notifyLeadMinutes,
    notificationsEnabled: settings.notificationsEnabled,
  };
}

function restoreSnapshot(snapshot: SavedSnapshot): void {
  const settings = useSettings.getState();
  if (snapshot.location) {
    settings.setLocation(snapshot.location);
  } else {
    settings.resetAllData();
  }
  if (snapshot.onboarded) {
    settings.completeOnboarding();
  } else {
    settings.resetOnboarding();
  }
  if (typeof snapshot.notifyLeadMinutes === 'number') {
    settings.setNotifyLeadMinutes(snapshot.notifyLeadMinutes);
  }
  if (typeof snapshot.notificationsEnabled === 'boolean') {
    settings.setNotificationsEnabled(snapshot.notificationsEnabled);
  }
  useDevices.setState({ devices: snapshot.devices.map((d) => ({ ...d })) });
}

export const useDemoStore = create<DemoState>((set, get) => ({
  active: false,
  step: 'normal',
  panelOpen: false,
  pushVisible: false,
  nowMs: DEMO_NOW_MS,
  savedSnapshot: null,

  activate: (existingSnapshot) => {
    if (get().active) return;
    const snapshot = existingSnapshot ?? captureCurrentSnapshot();
    if (!existingSnapshot) {
      kv.setItem(DEMO_SNAPSHOT_KEY, JSON.stringify(snapshot)).catch(() => undefined);
    }

    const settings = useSettings.getState();
    settings.setLocation({
      region: DEMO_LOCATION.region,
      queue: DEMO_LOCATION.queue,
      provider: DEMO_LOCATION.provider ?? 'dtek-kyiv',
    });
    settings.completeOnboarding();
    useDevices.setState({ devices: DEMO_DEVICES.map((d) => ({ ...d })) });

    set({
      active: true,
      step: 'normal',
      panelOpen: false,
      pushVisible: false,
      nowMs: DEMO_NOW_MS,
      savedSnapshot: snapshot,
    });
  },

  setStep: (step) => {
    set({
      step,
      panelOpen: false,
      pushVisible: step === 'changed',
    });
  },

  dismissPush: () => set({ pushVisible: false }),

  togglePanel: () => set((s) => ({ panelOpen: !s.panelOpen })),

  reset: () => {
    useSettings.getState().setLocation({
      region: DEMO_LOCATION.region,
      queue: DEMO_LOCATION.queue,
      provider: DEMO_LOCATION.provider ?? 'dtek-kyiv',
    });
    useSettings.getState().completeOnboarding();
    useDevices.setState({ devices: DEMO_DEVICES.map((d) => ({ ...d })) });
    set({
      step: 'normal',
      pushVisible: false,
    });
  },

  exit: () => {
    const snapshot = get().savedSnapshot;
    if (snapshot) {
      restoreSnapshot(snapshot);
    }
    kv.removeItem(DEMO_SNAPSHOT_KEY).catch(() => undefined);
    set({
      active: false,
      step: 'normal',
      panelOpen: false,
      pushVisible: false,
      savedSnapshot: null,
    });
  },
}));

/**
 * Reconciles URL ?demo=1 with the persisted snapshot in KV (BUG-022):
 * - When ?demo=1 is active: reuses an already-persisted snapshot if present (so reloading ?demo=1
 *   never overwrites real user data with demo fixtures), otherwise persists a snapshot first.
 * - When ?demo=1 is NOT active: if a leftover snapshot exists (the user closed/reloaded the tab
 *   without pressing "Exit demo"), restores the user's real settings and devices and clears the snapshot.
 */
export async function reconcileDemoFromUrl(isDemoUrl: boolean = hasDemoQueryParam()): Promise<boolean> {
  const existing = parseSavedSnapshot(await kv.getItem(DEMO_SNAPSHOT_KEY).catch(() => null));
  if (isDemoUrl) {
    if (!useDemoStore.getState().active) {
      const snapshot = existing ?? captureCurrentSnapshot();
      if (!existing) {
        await kv.setItem(DEMO_SNAPSHOT_KEY, JSON.stringify(snapshot)).catch(() => undefined);
      }
      useDemoStore.getState().activate(snapshot);
    }
    return true;
  }

  if (existing) {
    restoreSnapshot(existing);
    await kv.removeItem(DEMO_SNAPSHOT_KEY).catch(() => undefined);
    useDemoStore.setState({
      active: false,
      step: 'normal',
      panelOpen: false,
      pushVisible: false,
      savedSnapshot: null,
    });
  }
  return useDemoStore.getState().active;
}

export function ensureDemoFromUrl(): boolean {
  if (hasDemoQueryParam()) {
    useDemoStore.getState().activate();
    return true;
  }
  return useDemoStore.getState().active;
}
