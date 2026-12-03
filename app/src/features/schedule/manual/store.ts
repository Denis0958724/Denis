// Offline-first store for manually entered daily schedules (T-069).
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import type { ScheduleDay } from '@/domain/types';
import type { LocationKey } from '@/features/schedule/sync/cache';
import { kv } from '@/storage/kv';

export function manualLocationKey(loc: LocationKey): string {
  return `${loc.region}:${loc.provider ?? ''}:${loc.queue}`;
}

export interface ManualScheduleState {
  byLocation: Record<string, Record<string, ScheduleDay>>;
  saveDay: (loc: LocationKey, day: ScheduleDay) => void;
  removeDay: (loc: LocationKey, date: string) => void;
  clear: () => void;
}

export const useManualSchedules = create<ManualScheduleState>()(
  persist(
    (set) => ({
      byLocation: {},
      saveDay: (loc, day) =>
        set((state) => {
          const key = manualLocationKey(loc);
          const current = state.byLocation[key] ?? {};
          return {
            byLocation: {
              ...state.byLocation,
              [key]: { ...current, [day.date]: day },
            },
          };
        }),
      removeDay: (loc, date) =>
        set((state) => {
          const key = manualLocationKey(loc);
          const current = state.byLocation[key];
          if (!current || !(date in current)) return state;
          const nextLoc = { ...current };
          delete nextLoc[date];
          const nextAll = { ...state.byLocation };
          if (Object.keys(nextLoc).length === 0) {
            delete nextAll[key];
          } else {
            nextAll[key] = nextLoc;
          }
          return { byLocation: nextAll };
        }),
      clear: () => set({ byLocation: {} }),
    }),
    {
      name: 'manual-schedules.v1',
      storage: createJSONStorage(() => kv),
      partialize: (s) => ({ byLocation: s.byLocation }),
    },
  ),
);
