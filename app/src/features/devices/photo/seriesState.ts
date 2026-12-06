// Pure helpers for multi-frame device photo capture (T-147).
// Separated from React components so state transitions and best-frame selection are unit-tested.
import type { ChargeReading } from '@/ml/types';

import { isSureCharge } from './result';

/** Recommended minimum frames before "Готово" becomes the primary button. */
export const SERIES_MIN = 3;

/** Maximum frames in one capture series; reaching it starts recognition automatically. */
export const SERIES_MAX = 5;

export interface SeriesStep {
  count: number;
  target: number;
  max: number;
  /** User took 1-2 frames and may finish early without being forced to take more. */
  canFinishEarly: boolean;
  /** Recommended minimum reached: "Готово" is the primary action. */
  ready: boolean;
  /** Maximum reached: capture finishes automatically. */
  full: boolean;
  /** 1-based number of the next frame to shoot, capped at max. */
  nextNumber: number;
}

export function seriesStep(count: number): SeriesStep {
  const safe = Math.max(0, Math.floor(count));
  return {
    count: safe,
    target: SERIES_MIN,
    max: SERIES_MAX,
    canFinishEarly: safe >= 1 && safe < SERIES_MIN,
    ready: safe >= SERIES_MIN,
    full: safe >= SERIES_MAX,
    nextNumber: Math.min(safe + 1, SERIES_MAX),
  };
}

/**
 * Picks the best frame + charge reading from a series:
 * 1) the first reading confident enough to auto-save (`isSureCharge`),
 * 2) otherwise the non-null reading with the highest confidence,
 * 3) otherwise the first frame with `null`.
 */
export function pickBestChargeFrame<T>(
  frames: readonly T[],
  readings: readonly (ChargeReading | null)[],
): { frame: T; reading: ChargeReading | null } {
  let bestIdx = 0;
  let bestReading: ChargeReading | null = null;
  for (let i = 0; i < frames.length; i++) {
    const r = readings[i] ?? null;
    if (!r) continue;
    if (isSureCharge(r)) return { frame: frames[i], reading: r };
    if (!bestReading || r.confidence > bestReading.confidence) {
      bestIdx = i;
      bestReading = r;
    }
  }
  return { frame: frames[bestIdx], reading: bestReading };
}
