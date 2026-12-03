import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { kv } from '@/storage/kv';
import type { ThemeMode } from '@/theme/scheme';

export type { ThemeMode } from '@/theme/scheme';
export type Language = 'uk' | 'en';

export interface Location {
  region: string;
  queue: string;
  /** Operator id; needed in regions with several operators (Dnipropetrovsk: DTEK and CEK). */
  provider?: string | null;
  /** Street and house, kept only on the device; used to re-check the group where the operator assigns it by address. */
  address?: string | null;
  /** Opaque operator building id used only to re-check the queue via /v1/address/group. */
  buildingId?: string | null;
}

export interface SettingsState {
  language: Language;
  themeMode: ThemeMode;
  region: string | null;
  queue: string | null;
  provider: string | null;
  address: string | null;
  buildingId: string | null;
  notifyLeadMinutes: number;
  notificationsEnabled: boolean;
  onboarded: boolean;
  hydrated: boolean;
  setLanguage: (language: Language) => void;
  setThemeMode: (mode: ThemeMode) => void;
  setLocation: (location: Location) => void;
  setNotifyLeadMinutes: (minutes: number) => void;
  setNotificationsEnabled: (enabled: boolean) => void;
  completeOnboarding: () => void;
  resetOnboarding: () => void;
  resetAllData: () => void;
}

export const useSettings = create<SettingsState>()(
  persist(
    (set) => ({
      language: 'uk',
      themeMode: 'auto',
      region: null,
      queue: null,
      provider: null,
      address: null,
      buildingId: null,
      notifyLeadMinutes: 30,
      notificationsEnabled: false,
      onboarded: false,
      hydrated: false,
      setLanguage: (language) => set({ language }),
      setThemeMode: (themeMode) => set({ themeMode }),
      setLocation: ({ region, queue, provider = null, address = null, buildingId = null }) =>
        set({ region, queue, provider, address, buildingId }),
      setNotifyLeadMinutes: (notifyLeadMinutes) => set({ notifyLeadMinutes }),
      setNotificationsEnabled: (notificationsEnabled) => set({ notificationsEnabled }),
      completeOnboarding: () => set({ onboarded: true }),
      resetOnboarding: () => set({ onboarded: false }),
      resetAllData: () =>
        set({
          region: null,
          queue: null,
          provider: null,
          address: null,
          buildingId: null,
          notifyLeadMinutes: 30,
          notificationsEnabled: false,
          onboarded: false,
        }),
    }),
    {
      name: 'settings.v1',
      storage: createJSONStorage(() => kv),
      partialize: ({ hydrated: _hydrated, ...rest }) => rest,
      onRehydrateStorage: () => () => {
        useSettings.setState({ hydrated: true });
      },
    },
  ),
);
