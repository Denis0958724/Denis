// Gallery picker for the schedule photo import (T-089a). The user always picks the photo
// explicitly; nothing is read from the library in the background.
import * as ImagePicker from 'expo-image-picker';

export async function pickSchedulePhoto(): Promise<string | null> {
  const result = await ImagePicker.launchImageLibraryAsync({
    mediaTypes: ['images'],
    quality: 0.9,
    exif: false,
    allowsEditing: false,
  });
  if (result.canceled || result.assets.length === 0) return null;
  return result.assets[0].uri;
}
