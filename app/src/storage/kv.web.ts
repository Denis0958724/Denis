// Web key-value storage on localStorage. expo-sqlite on web needs wasm and
// cross-origin isolation headers, which free static hosting does not always give.
import type { KeyValueStorage } from './types';

function store(): Storage | null {
  try {
    return typeof window !== 'undefined' ? window.localStorage : null;
  } catch {
    return null;
  }
}

export const kv: KeyValueStorage = {
  async getItem(key) {
    return store()?.getItem(key) ?? null;
  },
  async setItem(key, value) {
    store()?.setItem(key, value);
  },
  async removeItem(key) {
    store()?.removeItem(key);
  },
};
