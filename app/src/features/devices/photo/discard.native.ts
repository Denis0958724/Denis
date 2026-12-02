// Android and iOS: the camera and the gallery picker write a copy of the photo into the app cache. After
// recognition the copy is deleted, so the photo is not kept anywhere (docs/PRIVACY.md, "Фото").
import { File } from 'expo-file-system';

export function discardPhoto(uri: string | null | undefined): void {
  if (!uri || !uri.startsWith('file:')) return;
  try {
    const file = new File(uri);
    if (file.exists) file.delete();
  } catch {
    // The OS may have cleared the cache already; a failure here must not break the screen.
  }
}
