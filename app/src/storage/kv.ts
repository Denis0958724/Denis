// Key-value storage for small persisted state (settings, cached schedule, devices).
// Native: expo-sqlite kv-store. Web: see kv.web.ts.
import Storage from 'expo-sqlite/kv-store';

import type { KeyValueStorage } from './types';

export const kv: KeyValueStorage = {
  getItem: (key) => Storage.getItem(key),
  setItem: (key, value) => Storage.setItem(key, value),
  removeItem: (key) => Storage.removeItem(key),
};
