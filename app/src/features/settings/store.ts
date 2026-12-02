import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { kv } from '@/storage/kv';
import type { ThemeMode } from '@/theme/scheme';

export type { ThemeMode } from '@/theme/scheme';
export type Language = 'uk' | 'en';

export interface SettingsState {
  language: Language;
  themeMode: ThemeMode;
  region: string | null;
  queue: string | null;
  address: string | null;
  notifyLeadMinutes: number;
  onboarded: boolean;
  hydrated: boolean;
  setLanguage: (language: Language) => void;
  setThemeMode: (mode: ThemeMode) => void;
  setLocation: (location: { region: string; queue: string; address?: string | null }) => void;
  setNotifyLeadMinutes: (minutes: number) => void;
  completeOnboarding: () => void;
  resetOnboarding: () => void;
}

export const useSettings = create<SettingsState>()(
  persist(
    (set) => ({
      language: 'uk',
      themeMode: 'auto',
      region: null,
      queue: null,
      address: null,
      notifyLeadMinutes: 30,
      onboarded: false,
      hydrated: false,
      setLanguage: (language) => set({ language }),
      setThemeMode: (themeMode) => set({ themeMode }),
      setLocation: ({ region, queue, address = null }) => set({ region, queue, address }),
      setNotifyLeadMinutes: (notifyLeadMinutes) => set({ notifyLeadMinutes }),
      completeOnboarding: () => set({ onboarded: true }),
      resetOnboarding: () => set({ onboarded: false }),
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
