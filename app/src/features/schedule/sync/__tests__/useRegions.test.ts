import type { RegionOut } from '@/api/types';

import { mergeRegionQueues } from '../useRegions';

jest.mock('@/storage/kv', () => ({
  kv: {
    getItem: async () => null,
    setItem: async () => undefined,
    removeItem: async () => undefined,
  },
}));

function provider(id: string, queues: string[]) {
  return {
    id,
    name_uk: id,
    name_en: id,
    coverage: 'auto' as const,
    queues,
    source_label_uk: id,
    source_label_en: id,
    source_url: `https://example.test/${id}`,
    updated_at: null,
  };
}

function region(id: string, providers: ReturnType<typeof provider>[], queues: string[] = []): RegionOut {
  return {
    id,
    name_uk: id,
    name_en: id,
    coverage: 'auto',
    available: true,
    providers,
    queues,
  };
}

describe('mergeRegionQueues', () => {
  it('keeps the live queues when the server already knows them', () => {
    const bundled = [region('kyiv-city', [provider('dtek-kyiv', ['1.1', '2.1'])])];
    const live = [region('kyiv-city', [provider('dtek-kyiv', ['1.1', '2.1', '3.1'])])];
    const merged = mergeRegionQueues(live, bundled);
    expect(merged[0].providers[0].queues).toEqual(['1.1', '2.1', '3.1']);
  });

  it('takes the bundled queues where the server has none yet', () => {
    // A fresh server has no collected schedules, so every provider comes back without queues.
    const bundled = [region('kyiv-city', [provider('dtek-kyiv', ['1.1', '2.1'])])];
    const live = [region('kyiv-city', [provider('dtek-kyiv', [])], [])];
    const merged = mergeRegionQueues(live, bundled);
    expect(merged[0].providers[0].queues).toEqual(['1.1', '2.1']);
    expect(merged[0].queues).toEqual(['1.1', '2.1']);
  });

  it('fills the queues of one provider and leaves the other one alone', () => {
    const bundled = [
      region('dnipropetrovsk', [provider('dtek-dnipropetrovsk', ['1.1']), provider('cek-dnipropetrovsk', ['5', '6'])]),
    ];
    const live = [
      region('dnipropetrovsk', [provider('dtek-dnipropetrovsk', ['1.1']), provider('cek-dnipropetrovsk', [])], []),
    ];
    const merged = mergeRegionQueues(live, bundled);
    expect(merged[0].providers[0].queues).toEqual(['1.1']);
    expect(merged[0].providers[1].queues).toEqual(['5', '6']);
  });

  it('does not invent providers that the server does not have', () => {
    const bundled = [region('kyiv-city', [provider('dtek-kyiv', ['1.1']), provider('other-kyiv', ['9'])])];
    const live = [region('kyiv-city', [provider('dtek-kyiv', [])])];
    const merged = mergeRegionQueues(live, bundled);
    expect(merged[0].providers.map((p) => p.id)).toEqual(['dtek-kyiv']);
  });

  it('leaves regions that are not in the bundled list untouched', () => {
    const live = [region('new-region', [provider('new-provider', [])])];
    const merged = mergeRegionQueues(live, []);
    expect(merged).toEqual(live);
  });
});
