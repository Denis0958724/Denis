// What the "add by photo" screen shows after recognition (T-018, 02_ДИЗАЙН.md 6.3). Pure functions, no React,
// so the decisions are covered by tests: recognized, unsure (pick one of three types), failed (manual input).

import type { DeviceKind } from '@/domain/types';
import type { Language } from '@/features/settings/store';
import type { ChargeReading, DeviceGuess, Rect } from '@/ml/types';

const NBSP = ' ';

/** Charge as the screen and the device form need it. Shares are 0..1. */
export interface ChargeView {
  /** The level passed to the form. For LEDs it is the middle of the range. */
  level: number;
  min: number;
  max: number;
  /** A range ("50–75 %"): only when the user says the last light blinks (the "Вкажіть заряд" sheet). */
  isRange: boolean;
  /** Counted lights, when the reader saw them: shown as "3 з 4 вогників ≈ 75 %" (Denis's decision, 6.3). */
  leds?: { lit: number; total: number };
}

export type PhotoOutcome =
  /** The type is confident. `alternatives` are the other two best types for a one-tap correction. */
  | { status: 'recognized'; kind: DeviceKind; alternatives: DeviceKind[]; charge: ChargeView | null }
  /**
   * The type is not confident: the user picks one of three. `likely` is the model's first guess when it is still
   * worth naming ("Схоже на: павербанк", already chosen, one tap to confirm), null when it is not.
   */
  | { status: 'unsure'; options: DeviceKind[]; likely: DeviceKind | null; charge: ChargeView | null }
  /** Only the charge was asked for (updating a device that already exists) and it was read. */
  | { status: 'charge'; charge: ChargeView }
  /** Nothing usable: the screen offers manual input. */
  | { status: 'failed' };

/**
 * Confidence from which a charge reading is saved without asking (Denis, 02_ДИЗАЙН.md 6.3). The same rule as
 * is_safe_display_autosave in ml/eval_charge_reader.py, calibrated in docs/models/charge_reader.md: LEDs from
 * 0.90 (1 % errors on val); digits from 0.95, because at 0.80 real station panels (Bluetti) and three-line
 * displays were read wrong. Readings below it (but above the reader's own minimum, otherwise they are null)
 * open the "Вкажіть заряд" sheet already filled in.
 */
export const AUTO_SAVE_CONFIDENCE: Record<ChargeReading['mode'], number> = { led: 0.9, display: 0.95, screenshot: 0.95 };

/** A single digit on a screen (0-9 %) is too easy to misread from a bigger number: always ask. */
export const AUTO_SAVE_MIN_DIGITS_PERCENT = 10;

export function isSureCharge(reading: ChargeReading | null): boolean {
  if (reading === null || reading.confidence < AUTO_SAVE_CONFIDENCE[reading.mode]) return false;
  // "No light is on" is also what the LED model says, very sure, about a dark or empty photo (0.958 on a plain
  // grey picture, checked on /v1/infer/charge): never save 0 % without asking.
  if (reading.mode === 'led') return (reading.segments?.lit ?? 0) > 0;
  return reading.percent.value >= AUTO_SAVE_MIN_DIGITS_PERCENT;
}

/**
 * What to tell the user when server recognition (the explicit button, T-018c) did not help: no connection
 * (status 0), or the server cannot recognize right now (503 not configured, model missing, anything else).
 */
export function serverErrorKey(error: unknown): string {
  const status = typeof error === 'object' && error !== null && 'status' in error ? (error as { status: unknown }).status : undefined;
  return status === 0 ? 'device.photo.serverOffline' : 'device.photo.serverUnavailable';
}

/** Offered when the photo gave a charge but no type at all: the devices people photograph most. */
export const FALLBACK_OPTIONS: readonly DeviceKind[] = ['powerbank', 'power_station', 'ups'];

export function chargeView(reading: ChargeReading | null): ChargeView | null {
  if (!reading) return null;
  const clamp = (p: number) => Math.min(1, Math.max(0, p / 100));
  if (reading.mode === 'led' && reading.segments && reading.segments.total > 0) {
    // "3 of 4" is about 75 %. A blinking last light cannot be seen on one photo; the user says so in the sheet.
    const { lit, total } = reading.segments;
    const level = Math.round(Math.min(1, Math.max(0, lit / total)) * 20) / 20;
    return { level, min: level, max: level, isRange: false, leds: { lit, total } };
  }
  const min = clamp(Math.min(reading.percent.min, reading.percent.value));
  const max = clamp(Math.max(reading.percent.max, reading.percent.value));
  return { level: clamp(reading.percent.value), min, max, isRange: max - min > 0.001 };
}

/**
 * @param guess result of the device type model, or null when there was none
 * @param reading result of the charge reader, or null
 * @param chargeOnly true when an existing device is being updated: its type is already known
 */
export function photoOutcome(guess: DeviceGuess | null, reading: ChargeReading | null, chargeOnly = false): PhotoOutcome {
  const charge = chargeView(reading);
  if (chargeOnly) return charge ? { status: 'charge', charge } : { status: 'failed' };
  if (guess && guess.accepted) {
    const alternatives = guess.top3.map((g) => g.kind).filter((k) => k !== guess.kind).slice(0, 2);
    return { status: 'recognized', kind: guess.kind, alternatives, charge };
  }
  if (guess && guess.top3.length > 0) {
    const options = unique([...guess.top3.map((g) => g.kind), ...FALLBACK_OPTIONS]).slice(0, 3);
    const likely = guess.top3[0].confidence >= LIKELY_MIN_CONFIDENCE ? guess.top3[0].kind : null;
    return { status: 'unsure', options, likely, charge };
  }
  if (charge) return { status: 'unsure', options: [...FALLBACK_OPTIONS], likely: null, charge };
  return { status: 'failed' };
}

/**
 * Below the model threshold the first guess is still worth naming in the middle band (T-139). Measured on the
 * clean device_type splits (docs/models/device_type.md): with confidence 0.30-0.65 the first guess is right in
 * 44-75 % of test photos and the right type is among the three in 82-96 %; below 0.30 the first guess is right
 * in 20-50 %. From this floor the screen says "Схоже на: <type>" with that type already chosen and asks to check.
 */
export const LIKELY_MIN_CONFIDENCE = 0.3;

/** The type chosen when the result opens: the recognized one, the likely one, or none (the user must pick). */
export function initialKind(outcome: PhotoOutcome): DeviceKind | null {
  if (outcome.status === 'recognized') return outcome.kind;
  if (outcome.status === 'unsure') return outcome.likely;
  return null;
}

function unique<T>(items: T[]): T[] {
  return [...new Set(items)];
}

/** "75 %" in Ukrainian (no-break space), "75%" in English; a range is "50–75 %" with an en dash. */
export function formatCharge(charge: ChargeView, lang: Language): string {
  const pct = (share: number) => Math.round(share * 100);
  const unit = lang === 'uk' ? `${NBSP}%` : '%';
  return charge.isRange ? `${pct(charge.min)}–${pct(charge.max)}${unit}` : `${pct(charge.level)}${unit}`;
}

/**
 * Device type name inside a sentence: "Розпізнано: павербанк". Lowers only the first letter, and only when the
 * second one is a lowercase letter, so abbreviations stay as they are ("ДБЖ", "UPS").
 */
export function kindInSentence(name: string, lang: Language): string {
  if (name.length < 2) return name;
  const second = name[1];
  const isLowerLetter = second !== second.toLocaleUpperCase(lang) && second === second.toLocaleLowerCase(lang);
  return isLowerLetter ? name[0].toLocaleLowerCase(lang) + name.slice(1) : name;
}

/** Query for the device form route (app/src/app/device/edit.tsx). */
export function formParams(kind: DeviceKind | null, charge: ChargeView | null, deviceId?: string): Record<string, string> {
  const params: Record<string, string> = { source: 'photo' };
  if (deviceId) params.id = deviceId;
  else if (kind) params.kind = kind;
  if (charge) params.level = String(Math.round(charge.level * 100) / 100);
  return params;
}

/**
 * Maps the guide frame drawn over the camera preview to pixels of the captured photo. The preview fills its
 * view like resizeMode "cover": the photo is scaled to cover the view and centered, the overflow is cut off.
 */
export function frameToPhoto(view: { width: number; height: number }, frame: Rect, photo: { width: number; height: number }): Rect {
  // Photo pixels per view pixel: with "cover" the photo side that fits exactly sets the scale.
  const scale = Math.min(photo.width / view.width, photo.height / view.height);
  const offsetX = (photo.width - view.width * scale) / 2;
  const offsetY = (photo.height - view.height * scale) / 2;
  const x = Math.max(0, offsetX + frame.x * scale);
  const y = Math.max(0, offsetY + frame.y * scale);
  const w = Math.min(photo.width - x, frame.w * scale);
  const h = Math.min(photo.height - y, frame.h * scale);
  return { x: Math.round(x), y: Math.round(y), w: Math.round(w), h: Math.round(h) };
}

/** The guide frame inside a preview of the given size: wide and low, like an LED strip or a small display. */
export function guideFrame(view: { width: number; height: number }): Rect {
  const w = Math.round(view.width * 0.72);
  const h = Math.round(Math.min(view.height * 0.32, w * 0.5));
  return { x: Math.round((view.width - w) / 2), y: Math.round((view.height - h) / 2), w, h };
}
