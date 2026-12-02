import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import type { Device } from '@/domain/types';
import { kv } from '@/storage/kv';

export interface DevicesState {
  devices: Device[];
  hydrated: boolean;
  add: (device: Device) => void;
  update: (id: string, patch: Partial<Omit<Device, 'id'>>) => void;
  remove: (id: string) => void;
  clear: () => void;
}

export const useDevices = create<DevicesState>()(
  persist(
    (set) => ({
      devices: [],
      hydrated: false,
      add: (device) => set((s) => ({ devices: [...s.devices, device] })),
      update: (id, patch) =>
        set((s) => ({ devices: s.devices.map((d) => (d.id === id ? { ...d, ...patch } : d)) })),
      remove: (id) =>
        set((s) => ({
          devices: s.devices
            .filter((d) => d.id !== id)
            .map((d) => (d.poweredBy === id ? { ...d, poweredBy: null } : d)),
        })),
      clear: () => set({ devices: [] }),
    }),
    {
      name: 'devices.v1',
      storage: createJSONStorage(() => kv),
      partialize: (s) => ({ devices: s.devices }),
      onRehydrateStorage: () => () => {
        useDevices.setState({ hydrated: true });
      },
    },
  ),
);

export function newDeviceId(): string {
  return `d_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}
