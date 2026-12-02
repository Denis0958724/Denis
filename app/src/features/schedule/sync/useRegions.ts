import { useQuery } from '@tanstack/react-query';

import { api } from '@/api/client';
import fallback from '@/api/regions.fallback.json';
import type { ProviderOut, RegionOut, RegionsResponse } from '@/api/types';
import type { Language } from '@/features/settings/store';

const fallbackRegions = fallback as RegionsResponse;

/** Regions from the server, or the bundled list when the server is unreachable. */
export function useRegions(): { regions: RegionOut[]; fromFallback: boolean; loading: boolean } {
  const query = useQuery({
    queryKey: ['regions'],
    queryFn: api.regions,
    staleTime: 60 * 60_000,
    placeholderData: fallbackRegions,
  });
  const data = query.isPlaceholderData || !query.data ? fallbackRegions : query.data;
  return { regions: data.regions, fromFallback: query.isPlaceholderData, loading: query.isFetching };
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
