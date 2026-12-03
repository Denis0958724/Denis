import { useMemo } from 'react';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import type { Device, ScheduleDay } from '@/domain/types';
import { dischargeSampleFromReadings, levelErrorFor, withPersonalEstimates, type EnergySample } from '@/planner';
import { kv } from '@/storage/kv';

/** Enough for months of readings; the model gives old ones little weight anyway (T-012). */
export const MAX_SAMPLES_PER_DEVICE = 200;

/**
 * A discharge sample from two level readings of the same device: the one saved before and the new one.
 * Only when both lie inside one planned outage (no mains, so the drop came from the loads) and the device
 * is still the same (type and capacity unchanged). Anything else gives null and is simply not recorded.
 */
export function sampleFromLevelChange(
  prev: Device,
  next: Device,
  devices: readonly Device[],
  days: ScheduleDay[],
): EnergySample | null {
  if (prev.id !== next.id || prev.capacityWh === null || next.capacityWh === null) return null;
  if (prev.kind !== next.kind || prev.capacityWh !== next.capacityWh) return null;
  if (!prev.levelAt || !next.levelAt || prev.levelAt === next.levelAt) return null;
  if (next.level >= prev.level) return null;
  // The rougher of the two readings decides how much the sample can be trusted.
  const levelError = Math.max(levelErrorFor(prev.levelSource), levelErrorFor(next.levelSource));
  return dischargeSampleFromReadings({
    device: next,
    devices,
    days,
    from: { level: prev.level, at: prev.levelAt },
    to: { level: next.level, at: next.levelAt },
    levelError,
  });
}

/** Adds a sample and keeps only the newest MAX_SAMPLES_PER_DEVICE of that device. Pure, for tests. */
export function withSample(samples: readonly EnergySample[], sample: EnergySample): EnergySample[] {
  const mine = samples.filter((s) => s.deviceId === sample.deviceId);
  const drop = Math.max(0, mine.length + 1 - MAX_SAMPLES_PER_DEVICE);
  const dropped = new Set(
    [...mine]
      .sort((a, b) => Date.parse(a.toAt) - Date.parse(b.toAt))
      .slice(0, drop),
  );
  return [...samples.filter((s) => !dropped.has(s)), sample];
}

export interface ReadingsState {
  /** Kept on this device only; never sent anywhere (docs/PRIVACY.md). */
  samples: EnergySample[];
  add: (sample: EnergySample) => void;
  /** Drops one reading, for example the automatic one when the user corrects the recognized charge. */
  removeSample: (deviceId: string, toAt: string) => void;
  removeDevice: (deviceId: string) => void;
  clear: () => void;
}

export const useReadings = create<ReadingsState>()(
  persist(
    (set) => ({
      samples: [],
      add: (sample) => set((s) => ({ samples: withSample(s.samples, sample) })),
      removeSample: (deviceId, toAt) =>
        set((s) => ({ samples: s.samples.filter((x) => !(x.deviceId === deviceId && x.toAt === toAt)) })),
      removeDevice: (deviceId) => set((s) => ({ samples: s.samples.filter((x) => x.deviceId !== deviceId) })),
      clear: () => set({ samples: [] }),
    }),
    {
      name: 'readings.v1',
      storage: createJSONStorage(() => kv),
      partialize: (s) => ({ samples: s.samples }),
    },
  ),
);

const HOUR_MS = 3_600_000;

/**
 * The devices with personal estimates from the readings on this phone (model 5, T-012), for the plan and
 * the device cards. Devices without readings stay exactly as they are. Recomputed at most once an hour:
 * the weights of the readings change over months, not minutes.
 */
export function usePersonalDevices(devices: Device[], now: number): Device[] {
  const samples = useReadings((s) => s.samples);
  const hour = Math.floor(now / HOUR_MS);
  return useMemo(
    () => (samples.length === 0 ? devices : withPersonalEstimates(devices, samples, hour * HOUR_MS)),
    [devices, samples, hour],
  );
}
