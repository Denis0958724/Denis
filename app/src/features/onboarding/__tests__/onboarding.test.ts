import { useDevices } from '@/features/devices/store';
import { cacheKey } from '@/features/schedule/sync/cache';
import { clearAllUserData } from '@/features/settings/clearAllData';
import { useSettings } from '@/features/settings/store';
import { kv } from '@/storage/kv';

import { filterQueues, filterRegions, needsCityLookup, normalizeManualQueue, supportsAddressLookup } from '../helpers';

jest.mock('@/storage/kv', () => {
  const mem = new Map<string, string>();
  return {
    kv: {
      getItem: async (k: string) => mem.get(k) ?? null,
      setItem: async (k: string, v: string) => {
        mem.set(k, v);
      },
      removeItem: async (k: string) => {
        mem.delete(k);
      },
    },
  };
});

const SAMPLE_REGIONS = [
  {
    id: 'kyiv-city',
    name_uk: 'м. Київ',
    name_en: 'Kyiv city',
    coverage: 'auto' as const,
    available: true,
    address_lookup: true,
    providers: [
      {
        id: 'dtek-kyiv',
        name_uk: 'ДТЕК',
        name_en: 'DTEK',
        coverage: 'auto' as const,
        queues: ['1.1', '19.1', '60.1'],
        source_label_uk: 'ДТЕК',
        source_label_en: 'DTEK',
        source_url: 'https://example.com',
        updated_at: null,
        address_lookup: true,
        address_needs_city: false,
      },
    ],
    queues: ['1.1', '19.1', '60.1'],
  },
  {
    id: 'dnipropetrovsk',
    name_uk: 'Дніпропетровська область',
    name_en: 'Dnipropetrovsk Oblast',
    coverage: 'auto' as const,
    available: true,
    address_lookup: true,
    providers: [
      {
        id: 'dtek-dnipro',
        name_uk: 'ДТЕК ДнЕМ',
        name_en: 'DTEK DnEM',
        coverage: 'auto' as const,
        queues: ['1.1', '2.1'],
        source_label_uk: 'ДТЕК',
        source_label_en: 'DTEK',
        source_url: 'https://example.com',
        updated_at: null,
        address_lookup: true,
        address_needs_city: true,
      },
    ],
    queues: ['1.1', '2.1'],
  },
  {
    id: 'crimea',
    name_uk: 'АР Крим',
    name_en: 'Crimea',
    coverage: 'manual' as const,
    available: false,
    providers: [],
    queues: [],
  },
];

describe('onboarding helpers', () => {
  it('filters available regions by Ukrainian, English, or slug', () => {
    expect(filterRegions(SAMPLE_REGIONS, '').map((r) => r.id)).toEqual(['kyiv-city', 'dnipropetrovsk']);
    expect(filterRegions(SAMPLE_REGIONS, 'київ').map((r) => r.id)).toEqual(['kyiv-city']);
    expect(filterRegions(SAMPLE_REGIONS, 'dnipro').map((r) => r.id)).toEqual(['dnipropetrovsk']);
    expect(filterRegions(SAMPLE_REGIONS, 'crimea')).toEqual([]);
  });

  it('filters queues cleanly', () => {
    expect(filterQueues(['1.1', '19.1', '60.1'], '19')).toEqual(['19.1']);
    expect(filterQueues(['1.1', '19.1', '60.1'], '')).toEqual(['1.1', '19.1', '60.1']);
  });

  it('normalizes and validates manual queue input', () => {
    expect(normalizeManualQueue(' 3,1 ')).toBe('3.1');
    expect(normalizeManualQueue('2-1')).toBe('2-1');
    expect(normalizeManualQueue('   ')).toBeNull();
    expect(normalizeManualQueue('bad queue!')).toBeNull();
  });

  it('checks address lookup and city flags', () => {
    const kyiv = SAMPLE_REGIONS[0];
    const dnipro = SAMPLE_REGIONS[1];
    expect(supportsAddressLookup(kyiv, kyiv.providers[0])).toBe(true);
    expect(needsCityLookup(kyiv.providers[0])).toBe(false);
    expect(needsCityLookup(dnipro.providers[0])).toBe(true);
  });
});

describe('clearAllUserData', () => {
  it('clears devices, schedule cache, and location settings', async () => {
    useSettings.getState().setLocation({
      region: 'kyiv-city',
      provider: 'dtek-kyiv',
      queue: '19.1',
      address: 'Хрещатик, 1',
      buildingId: 'b123',
    });
    useSettings.getState().completeOnboarding();
    useDevices.getState().add({
      id: 'd1',
      kind: 'powerbank',
      name: 'Anker',
      capacityWh: 72,
      level: 0.8,
      levelAt: '2026-12-03T00:00:00+02:00',
      levelSource: 'manual',
      chargeInputW: 30,
      priority: 1,
    });
    const key = cacheKey({ region: 'kyiv-city', provider: 'dtek-kyiv', queue: '19.1' });
    await kv.setItem(key, JSON.stringify({ response: { days: [] }, receivedAt: '2026-12-03T00:00:00+02:00' }));

    await clearAllUserData();

    expect(useDevices.getState().devices).toEqual([]);
    expect(useSettings.getState().onboarded).toBe(false);
    expect(useSettings.getState().region).toBeNull();
    expect(useSettings.getState().queue).toBeNull();
    expect(useSettings.getState().address).toBeNull();
    expect(useSettings.getState().buildingId).toBeNull();
    expect(await kv.getItem(key)).toBeNull();
  });
});
