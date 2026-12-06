import { runtime } from '../engine';
import { KEEP_SHARPNESS_RATIO, recognizeDeviceFrames, sharpFrames } from '../recognize';
import type { RgbaImage } from '../types';

function makeFlat(v: number): RgbaImage {
  const data = new Uint8Array(32 * 32 * 4);
  for (let i = 0; i < data.length; i += 4) {
    data[i] = data[i + 1] = data[i + 2] = v;
    data[i + 3] = 255;
  }
  return { width: 32, height: 32, data };
}

function makeSharp(seed: number): RgbaImage {
  const data = new Uint8Array(32 * 32 * 4);
  for (let y = 0; y < 32; y++) {
    for (let x = 0; x < 32; x++) {
      const i = (y * 32 + x) * 4;
      const v = ((Math.floor((x + seed) / 2) + Math.floor(y / 2)) % 2) * 255;
      data[i] = data[i + 1] = data[i + 2] = v;
      data[i + 3] = 255;
    }
  }
  return { width: 32, height: 32, data };
}

describe('sharpFrames (T-147)', () => {
  test('empty list returns empty', () => {
    expect(sharpFrames([])).toEqual([]);
  });

  test('drops frames below KEEP_SHARPNESS_RATIO of the sharpest', () => {
    expect(sharpFrames([100, 10, 80, 34, 35])).toEqual([0, 2, 4]);
    expect(KEEP_SHARPNESS_RATIO).toBeCloseTo(0.35, 5);
  });

  test('keeps all-zero frames safely via fallback or threshold', () => {
    const keep = sharpFrames([0, 0, 0]);
    expect(keep.length).toBeGreaterThan(0);
  });
});

describe('recognizeDeviceFrames (T-147)', () => {
  afterEach(() => {
    jest.restoreAllMocks();
  });

  test('returns null on empty input', async () => {
    expect(await recognizeDeviceFrames([])).toBeNull();
  });

  test('drops blurred frames and averages probabilities of sharp frames', async () => {
    // 2 sharp frames + 1 flat (blurry) frame; mock session returns different logits per call.
    const responses = [
      new Float32Array([4.0, 0.5, 0, 0, 0, 0, 0, 0, 0, 0]), // strongly powerbank (~0.85)
      new Float32Array([3.5, 0.5, 0, 0, 0, 0, 0, 0, 0, 0]), // strongly powerbank (~0.77)
    ];
    let call = 0;
    const run = jest.fn(async () => ({
      logits: { data: responses[call++], dims: [1, 10] },
    }));
    jest.spyOn(runtime, 'load').mockResolvedValue({ run });

    const res = await recognizeDeviceFrames([makeSharp(0), makeFlat(128), makeSharp(1)]);
    expect(run).toHaveBeenCalledTimes(2);
    expect(res).not.toBeNull();
    expect(res?.framesUsed).toBe(2);
    expect(res?.kind).toBe('powerbank');
    expect(res?.accepted).toBe(true);
  });
});
