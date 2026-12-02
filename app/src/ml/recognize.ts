// High-level recognition API used by the screens. Every function returns null when the model is
// missing, the runtime is unavailable or the result is not confident: the screen then offers
// manual input ("Не вдалося розпізнати - введіть вручну").
import { ctcGreedy, deviceGuessFromLogits, ledPercent, parsePercent } from './decode';
import { runtime } from './engine';
import registry from './models.json';
import { grayTensor, imagenetTensor, letterbox, resizeShortCenterCrop, toGray, toRgb } from './preprocess';
import type { ChargeReading, DeviceGuess, ModelEntry, RgbaImage } from './types';

const LED_MIN_CONFIDENCE = 0.6;
const DIGITS_MIN_CONFIDENCE = 0.7;

export function modelEntry(name: string): ModelEntry | undefined {
  return (registry.models as ModelEntry[]).find((m) => m.name === name);
}

export async function recognitionAvailable(): Promise<boolean> {
  return (registry.models as ModelEntry[]).length > 0 && (await runtime.available());
}

/** Device type from a photo of the whole device. */
export async function recognizeDevice(img: RgbaImage): Promise<DeviceGuess | null> {
  const m = modelEntry('device_type');
  if (!m) return null;
  const size = m.input.shape[2];
  const x = imagenetTensor(resizeShortCenterCrop(img, size), size, size);
  const s = await runtime.load(m);
  const out = await s.run({ [m.input.name]: { data: x, dims: [1, 3, size, size] } });
  return deviceGuessFromLogits(out[m.output.name].data, m.threshold ?? 0.6, m.output.classes);
}

/** Lit LED count inside the guide frame. `knownTotal` comes from the device profile or catalog. */
export async function readLeds(frame: RgbaImage, knownTotal?: number): Promise<ChargeReading | null> {
  const m = modelEntry('charge_led');
  if (!m) return null;
  const [, , h, w] = m.input.shape;
  const rgb = letterbox(toRgb(frame), frame.width, frame.height, 3, h, w);
  const s = await runtime.load(m);
  const p = (await s.run({ [m.input.name]: { data: imagenetTensor(rgb, h, w), dims: [1, 3, h, w] } }))[m.output.name].data;
  let lit = 0;
  for (let i = 1; i < 6; i++) if (p[i] > p[lit]) lit = i;
  let t = 0;
  for (let i = 1; i < 4; i++) if (p[6 + i] > p[6 + t]) t = i;
  const total = knownTotal ?? t + 2;
  const confidence = p[lit];
  if (confidence < LED_MIN_CONFIDENCE || lit > total) return null;
  return { mode: 'led', percent: ledPercent(lit, total), segments: { total, lit }, confidence };
}

/** Percent shown on a digital display inside the guide frame. */
export async function readDisplay(frame: RgbaImage): Promise<ChargeReading | null> {
  const m = modelEntry('digits');
  if (!m || !m.output.charset) return null;
  const [, , h, w] = m.input.shape;
  const g = letterbox(toGray(frame), frame.width, frame.height, 1, h, w);
  const s = await runtime.load(m);
  const out = (await s.run({ [m.input.name]: { data: grayTensor(g), dims: [1, 1, h, w] } }))[m.output.name];
  const [, steps, classes] = out.dims;
  const r = ctcGreedy(out.data, steps, classes, m.output.charset);
  const v = parsePercent(r.text);
  if (v === null || r.confidence < DIGITS_MIN_CONFIDENCE) return null;
  return { mode: 'display', percent: { value: v, min: v, max: v }, confidence: r.confidence };
}

/** Tries the display reader first (exact number), then LEDs. */
export async function readCharge(frame: RgbaImage, knownTotal?: number): Promise<ChargeReading | null> {
  const d = await readDisplay(frame).catch(() => null);
  if (d) return d;
  return readLeds(frame, knownTotal).catch(() => null);
}
