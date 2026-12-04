// Browser: the picked image is a blob:/data:/http: URL; downscale it before uploading so the photo
// never carries more pixels than the parser needs (the server also caps it).
import type { SchedulePhotoAnswer } from './serverPhotoShared';
import { postSchedulePhoto } from './serverPhotoShared';

const MAX_SIDE = 1600;

function loadElement(uri: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('image failed to load'));
    img.src = uri;
  });
}

async function loadJpegBlob(uri: string): Promise<Blob> {
  const el = await loadElement(uri);
  const scale = Math.min(1, MAX_SIDE / Math.max(el.naturalWidth, el.naturalHeight));
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(1, Math.round(el.naturalWidth * scale));
  canvas.height = Math.max(1, Math.round(el.naturalHeight * scale));
  const g = canvas.getContext('2d', { willReadFrequently: true });
  if (!g) throw new Error('2d canvas unavailable');
  g.imageSmoothingQuality = 'high';
  g.drawImage(el, 0, 0, canvas.width, canvas.height);
  return new Promise<Blob>((resolve, reject) => {
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error('canvas toBlob failed'))),
      'image/jpeg',
      0.85,
    );
  });
}

export async function inferSchedulePhoto(uri: string): Promise<SchedulePhotoAnswer> {
  const blob = await loadJpegBlob(uri);
  const form = new FormData();
  form.append('file', blob, 'schedule.jpg');
  return postSchedulePhoto(form);
}
