// Android and iOS: the camera photo is a JPEG on disk, so the upload sends the file URI
// directly. A charge photo is cropped to the guide frame first (expo-image-manipulator,
// the same context API as image.native.ts), a device photo is only downsampled.
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';

import { postInfer } from './serverFallbackShared';
import type { ChargeReading, DeviceGuess, Rect } from './types';

async function saveForUpload(uri: string, region: Rect | undefined, maxSide: number): Promise<string> {
  const ctx = ImageManipulator.manipulate(uri, region ? undefined : { maxWidth: maxSide, maxHeight: maxSide });
  if (region) {
    ctx.crop({ originX: Math.round(region.x), originY: Math.round(region.y), width: Math.round(region.w), height: Math.round(region.h) });
    const scale = maxSide / Math.max(region.w, region.h);
    if (scale < 1) ctx.resize({ width: Math.round(region.w * scale), height: null });
  }
  const ref = await ctx.renderAsync();
  const res = await ref.saveAsync({ format: SaveFormat.JPEG, compress: 0.85 });
  return res.uri;
}

function formWithFile(fileUri: string): FormData {
  const form = new FormData();
  // React Native FormData accepts a file descriptor; web FormData does not.
  form.append('file', { uri: fileUri, name: 'photo.jpg', type: 'image/jpeg' } as unknown as Blob);
  return form;
}

/** Device type from the whole photo, recognised on the server (explicit user action only). */
export async function inferDeviceOnServer(uri: string): Promise<DeviceGuess | null> {
  const fileUri = await saveForUpload(uri, undefined, 1024);
  return postInfer('device', formWithFile(fileUri));
}

/** Charge from the guide-frame part of the photo, recognised on the server. */
export async function inferChargeOnServer(
  uri: string,
  frame?: Rect,
  knownTotal?: number,
): Promise<ChargeReading | null> {
  const fileUri = await saveForUpload(uri, frame, 480);
  const form = formWithFile(fileUri);
  if (knownTotal !== undefined) form.append('known_total', String(knownTotal));
  return postInfer('charge', form);
}
