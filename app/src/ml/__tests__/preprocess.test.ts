import golden from './fixtures/preprocess_golden.json';
import { crop, grayTensor, imagenetTensor, letterbox, resize, resizeShortCenterCrop, sharpness, toGray, toRgb } from '../preprocess';
import type { RgbaImage } from '../types';

// Same smooth test pattern as the Python script that produced fixtures/preprocess_golden.json
// (ml/synth letterbox functions with OpenCV, torchvision Resize + CenterCrop).
function make(w: number, h: number): RgbaImage {
  const data = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4;
      data[i] = Math.round((x * 255) / (w - 1));
      data[i + 1] = Math.round((y * 255) / (h - 1));
      data[i + 2] = Math.round(128 + 100 * Math.sin(x / 7) * Math.cos(y / 5));
      data[i + 3] = 255;
    }
  }
  return { width: w, height: h, data };
}

function b64(s: string): Uint8Array {
  const bin = atob(s);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function meanAbsDiff(a: Uint8Array, b: Uint8Array): number {
  expect(a.length).toBe(b.length);
  let s = 0;
  for (let i = 0; i < a.length; i++) s += Math.abs(a[i] - b[i]);
  return s / a.length;
}

type Case = { w: number; h: number; gray64x192: string; rgb40x120: string; crop64: string };
const cases = golden as Record<string, Case>;

describe('preprocess matches the Python reference', () => {
  for (const [name, c] of Object.entries(cases)) {
    const img = make(c.w, c.h);

    test(`${name}: gray letterbox 64x192`, () => {
      const g = letterbox(toGray(img), img.width, img.height, 1, 64, 192);
      expect(meanAbsDiff(g, b64(c.gray64x192))).toBeLessThan(1.5);
    });

    test(`${name}: rgb letterbox 40x120`, () => {
      const r = letterbox(toRgb(img), img.width, img.height, 3, 40, 120);
      expect(meanAbsDiff(r, b64(c.rgb40x120))).toBeLessThan(1.5);
    });

    test(`${name}: resize short side and center crop 64`, () => {
      const r = resizeShortCenterCrop(img, 64);
      expect(meanAbsDiff(r, b64(c.crop64))).toBeLessThan(2.5);
    });
  }
});

describe('preprocess basics', () => {
  test('crop clamps to the image', () => {
    const img = make(10, 10);
    const c = crop(img, { x: -5, y: 8, w: 30, h: 30 });
    expect([c.width, c.height]).toEqual([10, 2]);
    expect(c.data[0]).toBe(img.data[8 * 10 * 4]);
  });

  test('resize keeps a constant image constant', () => {
    const src = new Uint8Array(17 * 9).fill(77);
    expect(Array.from(new Set(resize(src, 17, 9, 1, 5, 3)))).toEqual([77]);
    expect(Array.from(new Set(resize(src, 17, 9, 1, 40, 20)))).toEqual([77]);
  });

  test('tensors are normalised as in training', () => {
    expect(Array.from(grayTensor(new Uint8Array([0, 255])))).toEqual([-1, 1]);
    const t = imagenetTensor(new Uint8Array([255, 255, 255]), 1, 1);
    expect(t[0]).toBeCloseTo((1 - 0.485) / 0.229, 5);
    expect(t[2]).toBeCloseTo((1 - 0.406) / 0.225, 5);
  });

  test('sharpness is 0 for a flat image and higher for crisp edges than for a blurred copy (T-147)', () => {
    const flat: RgbaImage = { width: 32, height: 32, data: new Uint8Array(32 * 32 * 4).fill(120) };
    expect(sharpness(flat)).toBe(0);

    const sharpData = new Uint8Array(64 * 64 * 4);
    const blurryData = new Uint8Array(64 * 64 * 4);
    for (let y = 0; y < 64; y++) {
      for (let x = 0; x < 64; x++) {
        const i = (y * 64 + x) * 4;
        const vSharp = ((Math.floor(x / 4) + Math.floor(y / 4)) % 2) * 255;
        const vBlur = Math.round(128 + 20 * Math.sin(x / 8) * Math.cos(y / 8));
        sharpData[i] = sharpData[i + 1] = sharpData[i + 2] = vSharp;
        sharpData[i + 3] = 255;
        blurryData[i] = blurryData[i + 1] = blurryData[i + 2] = vBlur;
        blurryData[i + 3] = 255;
      }
    }
    const sSharp = sharpness({ width: 64, height: 64, data: sharpData });
    const sBlur = sharpness({ width: 64, height: 64, data: blurryData });
    expect(sSharp).toBeGreaterThan(sBlur * 10);
  });
});
