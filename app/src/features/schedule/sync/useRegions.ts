import { useQuery } from '@tanstack/react-query';
import { useMemo } from 'react';

import { api } from '@/api/client';
import fallback from '@/api/regions.fallback.json';
import type { ProviderOut, RegionOut, RegionsResponse } from '@/api/types';
import { useDemoStore } from '@/demo/store';
import type { Language } from '@/features/settings/store';

const fallbackRegions = fallback as RegionsResponse;

/**
 * The server only knows the queues it has already collected. On a fresh deploy, or while a
 * source cannot be read, `/regions` answers with an empty queue list and the queue picker
 * would have nothing to offer. The bundled list fills that gap: live queues win, the bundled
 * ones are used only where the server has none.
 */
export function mergeRegionQueues(live: RegionOut[], bundled: RegionOut[]): RegionOut[] {
  const bundledById = new Map(bundled.map((region) => [region.id, region]));
  return live.map((region) => {
    const bundledRegion = bundledById.get(region.id);
    if (!bundledRegion) return region;
    const bundledProviders = new Map(bundledRegion.providers.map((provider) => [provider.id, provider]));
    const providers = region.providers.map((provider) => {
      const bundledProvider = bundledProviders.get(provider.id);
      if (!bundledProvider || provider.queues.length > 0) return provider;
      return { ...provider, queues: bundledProvider.queues };
    });
    const queues = providers[0]?.queues ?? region.queues;
    return { ...region, providers, queues };
  });
}

/** Regions from the server, or the bundled list when the server is unreachable or demo mode is active. */
export function useRegions(): { regions: RegionOut[]; fromFallback: boolean; loading: boolean } {
  const demoActive = useDemoStore((s) => s.active);
  const query = useQuery({
    queryKey: ['regions'],
    queryFn: api.regions,
    enabled: !demoActive,
    staleTime: 60 * 60_000,
  });
  const live = demoActive ? null : (query.data?.regions ?? null);
  const regions = useMemo(
    () => (live ? mergeRegionQueues(live, fallbackRegions.regions) : fallbackRegions.regions),
    [live],
  );
  // The bundled list is shown until the server answers and whenever it cannot be reached.
  return { regions, fromFallback: !live, loading: demoActive ? false : query.isFetching };
}

export function regionName(region: Pick<RegionOut, 'name_uk' | 'name_en'>, lang: Language): string {
  return lang === 'uk' ? region.name_uk : region.name_en;
}

export function findProvider(
  regions: RegionOut[],
  regionId: string | null,
  providerId?: string | null,
): { region: RegionOut | null; provider: ProviderOut | null } {
  const region = regions.find((r) => r.id === regionId) ?? null;
  if (!region) return { region: null, provider: null };
  const provider = region.providers.find((p) => p.id === providerId) ?? region.providers[0] ?? null;
  return { region, provider };
}

export function sourceLabel(provider: ProviderOut | null, lang: Language): string | null {
  if (!provider) return null;
  return lang === 'uk' ? provider.source_label_uk : provider.source_label_en;
}
