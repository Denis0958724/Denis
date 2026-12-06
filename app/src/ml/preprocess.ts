// Image preprocessing for the recognition models. Pure functions on RGBA buffers, no platform APIs,
// so the same code runs in the browser, on Android and iOS, and in jest. The Python side
// (ml/synth/display.py letterbox_gray, ml/synth/led.py letterbox_rgb, torchvision Resize +
// CenterCrop) defines the reference behaviour; tests compare against values produced there.
import type { Rect, RgbaImage } from './types';

export const IMAGENET_MEAN = [0.485, 0.456, 0.406] as const;
export const IMAGENET_STD = [0.229, 0.224, 0.225] as const;

/** Crop a rectangle (clamped to the image). */
export function crop(img: RgbaImage, r: Rect): RgbaImage {
  const x0 = Math.max(0, Math.floor(r.x));
  const y0 = Math.max(0, Math.floor(r.y));
  const x1 = Math.min(img.width, Math.ceil(r.x + r.w));
  const y1 = Math.min(img.height, Math.ceil(r.y + r.h));
  const w = Math.max(1, x1 - x0);
  const h = Math.max(1, y1 - y0);
  const out = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) {
    const src = ((y0 + y) * img.width + x0) * 4;
    out.set(img.data.subarray(src, src + w * 4), y * w * 4);
  }
  return { width: w, height: h, data: out };
}

/**
 * Resize with area averaging when shrinking (like cv2.INTER_AREA) and bilinear interpolation
 * when enlarging. Works on any channel count; returns a new buffer.
 */
export function resize(
  src: Uint8Array | Uint8ClampedArray,
  sw: number,
  sh: number,
  ch: number,
  dw: number,
  dh: number,
): Uint8Array {
  const out = new Uint8Array(dw * dh * ch);
  const sx = sw / dw;
  const sy = sh / dh;
  if (sx >= 1 && sy >= 1) {
    for (let y = 0; y < dh; y++) {
      const fy0 = y * sy;
      const fy1 = fy0 + sy;
      for (let x = 0; x < dw; x++) {
        const fx0 = x * sx;
        const fx1 = fx0 + sx;
        const acc = new Array<number>(ch).fill(0);
        let wsum = 0;
        for (let yy = Math.floor(fy0); yy < Math.min(sh, Math.ceil(fy1)); yy++) {
          const wy = Math.min(yy + 1, fy1) - Math.max(yy, fy0);
          if (wy <= 0) continue;
          for (let xx = Math.floor(fx0); xx < Math.min(sw, Math.ceil(fx1)); xx++) {
            const wx = Math.min(xx + 1, fx1) - Math.max(xx, fx0);
            if (wx <= 0) continue;
            const wgt = wx * wy;
            const i = (yy * sw + xx) * ch;
            for (let c = 0; c < ch; c++) acc[c] += src[i + c] * wgt;
            wsum += wgt;
          }
        }
        const o = (y * dw + x) * ch;
        for (let c = 0; c < ch; c++) out[o + c] = Math.round(acc[c] / wsum);
      }
    }
    return out;
  }
  for (let y = 0; y < dh; y++) {
    const fy = Math.min(Math.max((y + 0.5) * sy - 0.5, 0), sh - 1);
    const y0 = Math.floor(fy);
    const y1 = Math.min(y0 + 1, sh - 1);
    const ty = fy - y0;
    for (let x = 0; x < dw; x++) {
      const fx = Math.min(Math.max((x + 0.5) * sx - 0.5, 0), sw - 1);
      const x0 = Math.floor(fx);
      const x1 = Math.min(x0 + 1, sw - 1);
      const tx = fx - x0;
      const o = (y * dw + x) * ch;
      for (let c = 0; c < ch; c++) {
        const a = src[(y0 * sw + x0) * ch + c];
        const b = src[(y0 * sw + x1) * ch + c];
        const d = src[(y1 * sw + x0) * ch + c];
        const e = src[(y1 * sw + x1) * ch + c];
        const top = a + (b - a) * tx;
        const bot = d + (e - d) * tx;
        out[o + c] = Math.round(top + (bot - top) * ty);
      }
    }
  }
  return out;
}

/** RGBA -> single channel luma (ITU-R BT.601, the same weights as OpenCV RGB2GRAY). */
export function toGray(img: RgbaImage): Uint8Array {
  const n = img.width * img.height;
  const out = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const r = img.data[i * 4];
    const g = img.data[i * 4 + 1];
    const b = img.data[i * 4 + 2];
    out[i] = Math.round(0.299 * r + 0.587 * g + 0.114 * b);
  }
  return out;
}

/** RGBA -> packed RGB. */
export function toRgb(img: RgbaImage): Uint8Array {
  const n = img.width * img.height;
  const out = new Uint8Array(n * 3);
  for (let i = 0; i < n; i++) {
    out[i * 3] = img.data[i * 4];
    out[i * 3 + 1] = img.data[i * 4 + 1];
    out[i * 3 + 2] = img.data[i * 4 + 2];
  }
  return out;
}

function median(values: number[]): number {
  const s = [...values].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

/**
 * Keep aspect ratio, fit into outW x outH, pad with the median of the resized image border
 * (per channel). Mirrors letterbox_gray / letterbox_rgb in ml/synth.
 */
export function letterbox(
  src: Uint8Array,
  sw: number,
  sh: number,
  ch: number,
  outH: number,
  outW: number,
): Uint8Array {
  const s = Math.min(outH / sh, outW / sw);
  const nh = Math.max(1, Math.round(sh * s));
  const nw = Math.max(1, Math.round(sw * s));
  const r = resize(src, sw, sh, ch, nw, nh);
  const fill: number[] = [];
  for (let c = 0; c < ch; c++) {
    const border: number[] = [];
    for (let x = 0; x < nw; x++) {
      border.push(r[x * ch + c], r[((nh - 1) * nw + x) * ch + c]);
    }
    for (let y = 0; y < nh; y++) {
      border.push(r[y * nw * ch + c], r[(y * nw + nw - 1) * ch + c]);
    }
    fill.push(Math.trunc(median(border)));
  }
  const out = new Uint8Array(outH * outW * ch);
  for (let i = 0; i < outH * outW; i++) for (let c = 0; c < ch; c++) out[i * ch + c] = fill[c];
  const top = (outH - nh) >> 1;
  const left = (outW - nw) >> 1;
  for (let y = 0; y < nh; y++) {
    out.set(r.subarray(y * nw * ch, (y + 1) * nw * ch), ((top + y) * outW + left) * ch);
  }
  return out;
}

/** Gray uint8 HxW -> float32 [1,1,H,W] scaled to -1..1 (digit reader). */
export function grayTensor(gray: Uint8Array): Float32Array {
  const out = new Float32Array(gray.length);
  for (let i = 0; i < gray.length; i++) out[i] = (gray[i] / 255 - 0.5) / 0.5;
  return out;
}

/** Packed RGB uint8 HxWx3 -> float32 [1,3,H,W] with ImageNet normalisation. */
export function imagenetTensor(rgb: Uint8Array, h: number, w: number): Float32Array {
  const out = new Float32Array(3 * h * w);
  const plane = h * w;
  for (let i = 0; i < plane; i++) {
    for (let c = 0; c < 3; c++) {
      out[c * plane + i] = (rgb[i * 3 + c] / 255 - IMAGENET_MEAN[c]) / IMAGENET_STD[c];
    }
  }
  return out;
}

/**
 * Sharpness of a frame: variance of the 4-neighbour Laplacian of its luma, on a copy whose long side is at
 * most `side` px (so the number does not depend on the camera resolution). A motion-blurred frame scores far
 * below a sharp one of the same scene; used to drop blurred frames of a series (T-147).
 */
export function sharpness(img: RgbaImage, side = 160): number {
  const s = Math.min(1, side / Math.max(img.width, img.height));
  const w = Math.max(3, Math.round(img.width * s));
  const h = Math.max(3, Math.round(img.height * s));
  const g = resize(toGray(img), img.width, img.height, 1, w, h);
  let sum = 0;
  let sumSq = 0;
  let n = 0;
  for (let y = 1; y < h - 1; y++) {
    for (let x = 1; x < w - 1; x++) {
      const i = y * w + x;
      const lap = g[i - 1] + g[i + 1] + g[i - w] + g[i + w] - 4 * g[i];
      sum += lap;
      sumSq += lap * lap;
      n++;
    }
  }
  if (n === 0) return 0;
  const mean = sum / n;
  return sumSq / n - mean * mean;
}

/** torchvision Resize(size) on the short side followed by CenterCrop(size). Returns packed RGB. */
export function resizeShortCenterCrop(img: RgbaImage, size: number): Uint8Array {
  const rgb = toRgb(img);
  const s = size / Math.min(img.width, img.height);
  const nw = Math.max(size, Math.round(img.width * s));
  const nh = Math.max(size, Math.round(img.height * s));
  const r = resize(rgb, img.width, img.height, 3, nw, nh);
  const left = Math.round((nw - size) / 2);
  const top = Math.round((nh - size) / 2);
  const out = new Uint8Array(size * size * 3);
  for (let y = 0; y < size; y++) {
    out.set(r.subarray(((top + y) * nw + left) * 3, ((top + y) * nw + left + size) * 3), y * size * 3);
  }
  return out;
}
