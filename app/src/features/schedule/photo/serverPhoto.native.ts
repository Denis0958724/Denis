// Native: hand the picked file to fetch through React Native's FormData file object.
import type { SchedulePhotoAnswer } from './serverPhotoShared';
import { postSchedulePhoto } from './serverPhotoShared';

export async function inferSchedulePhoto(uri: string): Promise<SchedulePhotoAnswer> {
  const form = new FormData();
  form.append('file', { uri, name: 'schedule.jpg', type: 'image/jpeg' } as unknown as Blob);
  return postSchedulePhoto(form);
}
