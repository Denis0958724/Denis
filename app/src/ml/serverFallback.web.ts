// Browser: the photo URI is a blob:, data: or http: URL. It is loaded through a canvas
// (downsampled, cropped to the guide frame for charge) and re-encoded as a JPEG blob,
// so the upload never carries more pixels than the on-device path would see.
import type { ChargeReading, DeviceGuess, Rect } from './types';
import { postInfer } from './serverFallbackShared';

function loadElement(uri: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('image failed to load'));
    img.src = uri;
  });
}

async function loadJpegBlob(uri: string, maxSide: number, region?: Rect): Promise<Blob> {
  const el = await loadElement(uri);
  const sx = region ? Math.max(0, region.x) : 0;
  const sy = region ? Math.max(0, region.y) : 0;
  const sw = region ? Math.min(region.w, el.naturalWidth - sx) : el.naturalWidth;
  const sh = region ? Math.min(region.h, el.naturalHeight - sy) : el.naturalHeight;
  const scale = Math.min(1, maxSide / Math.max(sw, sh));
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(1, Math.round(sw * scale));
  canvas.height = Math.max(1, Math.round(sh * scale));
  const g = canvas.getContext('2d', { willReadFrequently: true });
  if (!g) throw new Error('2d canvas unavailable');
  g.imageSmoothingQuality = 'high';
  g.drawImage(el, sx, sy, sw, sh, 0, 0, canvas.width, canvas.height);
  return new Promise<Blob>((resolve, reject) => {
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error('canvas toBlob failed'))),
      'image/jpeg',
      0.85,
    );
  });
}

function formWithBlob(blob: Blob): FormData {
  const form = new FormData();
  form.append('file', blob, 'photo.jpg');
  return form;
}

/** Device type from the whole photo, recognised on the server (explicit user action only). */
export async function inferDeviceOnServer(uri: string): Promise<DeviceGuess | null> {
  const blob = await loadJpegBlob(uri, 1024);
  return postInfer('device', formWithBlob(blob));
}

/** Charge from the guide-frame part of the photo, recognised on the server. */
export async function inferChargeOnServer(
  uri: string,
  frame?: Rect,
  knownTotal?: number,
): Promise<ChargeReading | null> {
  const blob = await loadJpegBlob(uri, 480, frame);
  const form = formWithBlob(blob);
  if (knownTotal !== undefined) form.append('known_total', String(knownTotal));
  return postInfer('charge', form);
}
