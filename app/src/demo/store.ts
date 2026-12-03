import { create } from 'zustand';

import type { Device } from '@/domain/types';
import { useDevices } from '@/features/devices/store';
import { useSettings, type Location } from '@/features/settings/store';

import { DEMO_DEVICES, DEMO_LOCATION, DEMO_NOW_MS, type DemoStep } from './fixtures';

interface SavedSnapshot {
  onboarded: boolean;
  location: Location | null;
  devices: Device[];
}

export interface DemoState {
  active: boolean;
  step: DemoStep;
  panelOpen: boolean;
  pushVisible: boolean;
  nowMs: number;
  savedSnapshot: SavedSnapshot | null;
  activate: () => void;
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

export const useDemoStore = create<DemoState>((set, get) => ({
  active: false,
  step: 'normal',
  panelOpen: false,
  pushVisible: false,
  nowMs: DEMO_NOW_MS,
  savedSnapshot: null,

  activate: () => {
    if (get().active) return;
    const settings = useSettings.getState();
    const devices = useDevices.getState().devices;
    const snapshot: SavedSnapshot = {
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
      devices,
    };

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
    const settings = useSettings.getState();
    if (snapshot) {
      if (snapshot.location) {
        settings.setLocation(snapshot.location);
      } else {
        settings.resetAllData();
      }
      if (!snapshot.onboarded) {
        settings.resetOnboarding();
      }
      useDevices.setState({ devices: snapshot.devices });
    }
    set({
      active: false,
      step: 'normal',
      panelOpen: false,
      pushVisible: false,
      savedSnapshot: null,
    });
  },
}));

export function ensureDemoFromUrl(): boolean {
  if (hasDemoQueryParam()) {
    useDemoStore.getState().activate();
    return true;
  }
  return useDemoStore.getState().active;
}
