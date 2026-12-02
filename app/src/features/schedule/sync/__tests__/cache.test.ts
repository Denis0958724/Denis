import type { KeyValueStorage } from '@/storage/types';

import { cacheKey, loadCachedSchedule, saveCachedSchedule, type CachedSchedule } from '../cache';

function memoryKv(): KeyValueStorage & { data: Map<string, string> } {
  const data = new Map<string, string>();
  return {
    data,
    getItem: async (k) => data.get(k) ?? null,
    setItem: async (k, v) => {
      data.set(k, v);
    },
    removeItem: async (k) => {
      data.delete(k);
    },
  };
}

const value: CachedSchedule = {
  receivedAt: '2026-12-05T13:02:11+02:00',
  response: {
    region: 'kyiv-city',
    provider: 'dtek-kyiv',
    queue: '3.1',
    days: [],
    updated_at: null,
    version_hash: 'sha256:x',
    changes_today: 0,
  },
};

describe('schedule cache', () => {
  it('keys include region, provider and queue', () => {
    expect(cacheKey({ region: 'dnipropetrovsk', provider: 'cek-dnipropetrovsk', queue: '5' })).toBe(
      'schedule.v1:dnipropetrovsk|cek-dnipropetrovsk|5',
    );
    expect(cacheKey({ region: 'kyiv-city', queue: '3.1' })).toBe('schedule.v1:kyiv-city||3.1');
  });

  it('round-trips a response', async () => {
    const kv = memoryKv();
    const loc = { region: 'kyiv-city', queue: '3.1' };
    await saveCachedSchedule(kv, loc, value);
    await expect(loadCachedSchedule(kv, loc)).resolves.toEqual(value);
    await expect(loadCachedSchedule(kv, { region: 'kyiv-city', queue: '4.1' })).resolves.toBeNull();
  });

  it('ignores broken entries', async () => {
    const kv = memoryKv();
    const loc = { region: 'kyiv-city', queue: '3.1' };
    kv.data.set(cacheKey(loc), '{not json');
    await expect(loadCachedSchedule(kv, loc)).resolves.toBeNull();
    kv.data.set(cacheKey(loc), JSON.stringify({ response: { days: 'x' }, receivedAt: 1 }));
    await expect(loadCachedSchedule(kv, loc)).resolves.toBeNull();
  });
});
