// Types for on-device recognition. Output shapes follow docs/CONTRACTS.md section 5.
import type { DeviceKind } from '@/domain/types';

/** Decoded image, RGBA 8 bit, row-major (the layout of canvas ImageData and jpeg-js). */
export interface RgbaImage {
  width: number;
  height: number;
  data: Uint8Array | Uint8ClampedArray;
}

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface DeviceGuess {
  kind: DeviceKind;
  confidence: number;
  /** Three best classes, best first. Shown when the result is not confident. */
  top3: { kind: DeviceKind; confidence: number }[];
  /** True when confidence reaches the threshold from the model manifest. */
  accepted: boolean;
}

export type ChargeMode = 'led' | 'display' | 'screenshot';

export interface ChargeReading {
  mode: ChargeMode;
  /** Percent 0..100. For LEDs it is a range, value is its rounded middle. */
  percent: { value: number; min: number; max: number };
  segments?: { total: number; lit: number };
  confidence: number;
  box?: [number, number, number, number];
}

/** One entry of ml/models/manifest.json (only the fields the app reads). */
export interface ModelEntry {
  name: string;
  version: string;
  file: string;
  sha256: string;
  size_bytes: number;
  precision: string;
  threshold?: number;
  input: { name: string; shape: number[] };
  output: { name: string; classes?: string[]; charset?: string; blank?: number; shape?: number[] };
}
