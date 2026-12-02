// Browser: load an image URI (blob:, data:, http:) into RGBA pixels through a canvas.
import type { Rect, RgbaImage } from './types';

function loadElement(uri: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('image failed to load'));
    img.src = uri;
  });
}

export async function loadImage(uri: string, maxSide = 640, region?: Rect): Promise<RgbaImage> {
  const el = await loadElement(uri);
  const sx = region ? Math.max(0, region.x) : 0;
  const sy = region ? Math.max(0, region.y) : 0;
  const sw = region ? Math.min(region.w, el.naturalWidth - sx) : el.naturalWidth;
  const sh = region ? Math.min(region.h, el.naturalHeight - sy) : el.naturalHeight;
  const scale = Math.min(1, maxSide / Math.max(sw, sh));
  const w = Math.max(1, Math.round(sw * scale));
  const h = Math.max(1, Math.round(sh * scale));
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const g = canvas.getContext('2d', { willReadFrequently: true });
  if (!g) throw new Error('2d canvas unavailable');
  g.imageSmoothingQuality = 'high';
  g.drawImage(el, sx, sy, sw, sh, 0, 0, w, h);
  const d = g.getImageData(0, 0, w, h);
  return { width: w, height: h, data: d.data };
}
