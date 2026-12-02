// Android and iOS: load a photo by URI into RGBA pixels. The image is downsampled while decoding
// (maxWidth/maxHeight), re-encoded as JPEG in memory and decoded with jpeg-js, so the full camera
// resolution never sits in JS memory (important on 2 GB phones).
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import { decode as decodeJpeg } from 'jpeg-js';

import type { Rect, RgbaImage } from './types';

function base64ToBytes(b64: string): Uint8Array {
  const bin = globalThis.atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

/**
 * @param uri file or content URI from the camera or the gallery
 * @param maxSide longest side after downsampling
 * @param region optional crop in source pixels (the guide frame), applied before resizing
 */
export async function loadImage(uri: string, maxSide = 640, region?: Rect): Promise<RgbaImage> {
  const ctx = ImageManipulator.manipulate(uri, region ? undefined : { maxWidth: maxSide, maxHeight: maxSide });
  if (region) {
    ctx.crop({ originX: Math.round(region.x), originY: Math.round(region.y), width: Math.round(region.w), height: Math.round(region.h) });
    const scale = maxSide / Math.max(region.w, region.h);
    if (scale < 1) ctx.resize({ width: Math.round(region.w * scale), height: null });
  }
  const ref = await ctx.renderAsync();
  const res = await ref.saveAsync({ format: SaveFormat.JPEG, compress: 0.95, base64: true });
  if (!res.base64) throw new Error('image manipulator returned no data');
  const raw = decodeJpeg(base64ToBytes(res.base64), { useTArray: true, formatAsRGBA: true });
  return { width: raw.width, height: raw.height, data: raw.data };
}
