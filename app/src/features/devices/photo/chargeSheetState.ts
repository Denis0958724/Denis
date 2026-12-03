// The "Вкажіть заряд" sheet (Denis's decision, 02_ДИЗАЙН.md 6.3, 01 section 5.2): when the photo gave no charge,
// an unsure one, or the user taps "Виправити", they say what they see on the device. Pure functions, no React.

import type { LevelSource } from '@/domain/types';
import type { ChargeReading } from '@/ml/types';

import type { ChargeView } from './result';

export type SheetMode = 'leds' | 'display' | 'hidden';

export const LED_TOTALS = [2, 3, 4, 5] as const;
export type LedTotal = (typeof LED_TOTALS)[number];

/** Level used for "Не знаю": careful, so the plan rather charges too early than too late. */
export const UNKNOWN_LEVEL = 0.25;

export interface SheetState {
  /** Null until the user picks what they see; a recognized result picks it for them. */
  mode: SheetMode | null;
  total: LedTotal;
  lit: number;
  /** The last lit LED blinks: one photo cannot tell, so the answer is a range. */
  blinking: boolean;
  /** What is typed in the "screen with percent" field. */
  displayText: string;
  /** Slider for "Не видно", 0..1 in steps of 0.05. */
  slider: number;
}

export interface SheetAnswer {
  charge: ChargeView;
  levelSource: LevelSource;
}

const round5 = (share: number) => Math.min(1, Math.max(0, Math.round(share * 20) / 20));

function clampTotal(total: number): LedTotal {
  return (LED_TOTALS.find((t) => t >= total) ?? 5) as LedTotal;
}

/**
 * Initial state. A reading from the model selects its variant and fills it in, so the user only confirms.
 * `previousLevel` (the level saved before, if any) is where the slider starts.
 */
export function initialSheet(reading: ChargeReading | null, previousLevel?: number): SheetState {
  const base: SheetState = {
    mode: null,
    total: 4,
    lit: 0,
    blinking: false,
    displayText: '',
    slider: round5(previousLevel ?? 0.5),
  };
  if (!reading) return base;
  if (reading.mode === 'led' && reading.segments) {
    const total = clampTotal(reading.segments.total);
    return { ...base, mode: 'leds', total, lit: Math.min(total, Math.max(0, reading.segments.lit)) };
  }
  if (reading.mode === 'display' || reading.mode === 'screenshot') {
    const value = Math.round(Math.min(100, Math.max(0, reading.percent.value)));
    return { ...base, mode: 'display', displayText: String(value), slider: round5(value / 100) };
  }
  return { ...base, mode: 'hidden', slider: round5(reading.percent.value / 100) };
}

/** Tapping a drawn LED: it and all before it are lit. Tapping the last lit one again turns it off. */
export function tapLed(state: SheetState, index: number): SheetState {
  const wanted = index + 1;
  const lit = state.lit === wanted ? index : wanted;
  return { ...state, mode: 'leds', lit, blinking: lit === 0 ? false : state.blinking };
}

export function setTotal(state: SheetState, total: LedTotal): SheetState {
  return { ...state, mode: 'leds', total, lit: Math.min(state.lit, total) };
}

/** Only digits, at most three. The value itself is checked by `sheetAnswer`. */
export function cleanDisplayText(text: string): string {
  return text.replace(/\D/g, '').slice(0, 3);
}

/**
 * What the sheet saves, or null when the chosen variant is not filled in correctly yet.
 * LEDs: 3 of 4 is about 75 %; with the last one blinking, 50-75 %. Nothing lit is about 5 %.
 */
export function sheetAnswer(state: SheetState): SheetAnswer | null {
  if (state.mode === 'leds') {
    const { total, lit } = state;
    if (lit === 0) return { charge: single(0.05), levelSource: 'manual' };
    if (state.blinking) {
      const min = (lit - 1) / total;
      const max = lit / total;
      return { charge: { level: round5((min + max) / 2), min, max, isRange: true }, levelSource: 'manual' };
    }
    return { charge: single(lit / total), levelSource: 'manual' };
  }
  if (state.mode === 'display') {
    if (!/^\d{1,3}$/.test(state.displayText)) return null;
    const value = Number(state.displayText);
    if (value > 100) return null;
    // The number on a screen is exact: no rounding to 5 % (that is only for lights and the slider).
    const level = value / 100;
    return { charge: { level, min: level, max: level, isRange: false }, levelSource: 'manual' };
  }
  if (state.mode === 'hidden') return { charge: single(state.slider), levelSource: 'manual' };
  return null;
}

/** "Не знаю": a careful estimate, marked as such on the device card. */
export function unknownAnswer(): SheetAnswer {
  return { charge: single(UNKNOWN_LEVEL), levelSource: 'estimate' };
}

function single(share: number): ChargeView {
  const level = round5(share);
  return { level, min: level, max: level, isRange: false };
}
