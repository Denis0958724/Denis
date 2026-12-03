// A device the user did not name gets the name of its type at the moment it was saved, in the language of that
// moment ("Роутер"). Shown in another language it would read "so Роутер keeps working" (BUG-014). Such names are
// recognized here and shown in the current language; names the user typed are shown as they are.
import en from '@locales/en.json';
import uk from '@locales/uk.json';

import type { Device } from '@/domain/types';

const KIND_LABELS = [uk.device.kind, en.device.kind] as Record<Device['kind'], string>[];

export function isTypeName(device: Pick<Device, 'kind' | 'name'>): boolean {
  const name = device.name.trim();
  return name === '' || KIND_LABELS.some((labels) => labels[device.kind] === name);
}

/** The name to show: the user's own name, or the type in the current language. */
export function deviceDisplayName(device: Pick<Device, 'kind' | 'name'>, t: (key: string) => string): string {
  return isTypeName(device) ? t(`device.kind.${device.kind}`) : device.name;
}
