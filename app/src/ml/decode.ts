// Post-processing of model outputs: CTC decoding, percent parsing, LED ranges, softmax.
import { DEVICE_KINDS, type DeviceKind } from '@/domain/types';

import type { ChargeReading, DeviceGuess } from './types';

export function softmax(logits: ArrayLike<number>): number[] {
  let max = -Infinity;
  for (let i = 0; i < logits.length; i++) max = Math.max(max, logits[i]);
  const e = Array.from(logits, (v) => Math.exp(v - max));
  const s = e.reduce((a, b) => a + b, 0);
  return e.map((v) => v / s);
}

/**
 * Best-path CTC decoding of log-probabilities [T, K] (row-major), blank = 0.
 * Confidence is the smallest max-probability among emitted characters (0 when nothing emitted).
 */
export function ctcGreedy(
  logprobs: ArrayLike<number>,
  steps: number,
  classes: number,
  charset: string,
): { text: string; confidence: number } {
  let text = '';
  let conf = 1;
  let prev = 0;
  for (let t = 0; t < steps; t++) {
    let best = 0;
    let bestV = -Infinity;
    for (let k = 0; k < classes; k++) {
      const v = logprobs[t * classes + k];
      if (v > bestV) {
        bestV = v;
        best = k;
      }
    }
    if (best !== 0 && best !== prev) {
      text += charset[best - 1];
      conf = Math.min(conf, Math.exp(bestV));
    }
    prev = best;
  }
  return { text, confidence: text ? conf : 0 };
}

/** Battery percent from recognised text: "85%", "85", "100 %". Null when it is not a 0..100 number. */
export function parsePercent(text: string): number | null {
  const m = /^(\d{1,3})%?$/.exec(text.replace(/\s/g, ''));
  if (!m) return null;
  const v = Number(m[1]);
  if (v > 100) return null;
  if (m[1].length > 1 && m[1].startsWith('0')) return null;
  return v;
}

/**
 * Charge range from lit LEDs. Typical firmware lights k of n segments when the charge is in
 * ((k-1)/n, k/n]; zero lit means empty or switched off. The value is the middle of the range
 * rounded to 5 %.
 */
export function ledPercent(lit: number, total: number): ChargeReading['percent'] {
  const n = Math.max(1, total);
  const k = Math.min(Math.max(0, lit), n);
  if (k === 0) return { value: 0, min: 0, max: 5 };
  const min = Math.round(((k - 1) / n) * 100);
  const max = Math.round((k / n) * 100);
  const value = Math.min(100, Math.round((min + max) / 2 / 5) * 5);
  return { value, min, max };
}

export function deviceGuessFromLogits(logits: ArrayLike<number>, threshold: number, classes?: string[]): DeviceGuess {
  return deviceGuessFromProbs(softmax(logits), threshold, classes);
}

/** The guess from class probabilities (one frame's softmax, or the average over several frames). */
export function deviceGuessFromProbs(p: readonly number[], threshold: number, classes?: string[]): DeviceGuess {
  const names = (classes ?? DEVICE_KINDS) as DeviceKind[];
  const order = p.map((v, i) => [v, i] as const).sort((a, b) => b[0] - a[0]);
  const top3 = order.slice(0, 3).map(([v, i]) => ({ kind: names[i], confidence: v }));
  return { kind: top3[0].kind, confidence: top3[0].confidence, top3, accepted: top3[0].confidence >= threshold };
}

/**
 * Class probabilities averaged over the frames of one device (T-147). The plain mean, not the product: on the
 * clean D1 test split with three views per photo the product made 17.5 % of answers confidently wrong, the
 * mean 2.9 % (one frame: 3.8 %), while on Denis's photos the mean of three frames puts the right type first in
 * 98 % of cases (one frame: 81 %).
 */
export function averageProbs(frames: readonly (readonly number[])[]): number[] {
  if (frames.length === 0) return [];
  const out = new Array<number>(frames[0].length).fill(0);
  for (const p of frames) for (let i = 0; i < out.length; i++) out[i] += p[i] / frames.length;
  return out;
}
