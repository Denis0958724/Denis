import type { ProviderOut, RegionOut } from '@/api/types';

export interface ProviderAddressFlags {
  address_lookup?: boolean;
  address_needs_city?: boolean;
}

export function supportsAddressLookup(
  region: (RegionOut & ProviderAddressFlags) | null,
  provider: (ProviderOut & ProviderAddressFlags) | null,
): boolean {
  if (provider && typeof provider.address_lookup === 'boolean') {
    return provider.address_lookup;
  }
  return Boolean(region?.address_lookup);
}

export function needsCityLookup(provider: (ProviderOut & ProviderAddressFlags) | null): boolean {
  return Boolean(provider?.address_needs_city);
}

export function filterRegions(regions: RegionOut[], query: string): RegionOut[] {
  const q = query.trim().toLowerCase();
  const available = regions.filter((r) => r.available);
  if (!q) return available;
  return available.filter(
    (r) => r.name_uk.toLowerCase().includes(q) || r.name_en.toLowerCase().includes(q) || r.id.toLowerCase().includes(q),
  );
}

export function filterQueues(queues: string[], query: string): string[] {
  const q = query.trim().toLowerCase();
  if (!q) return queues;
  return queues.filter((item) => item.toLowerCase().includes(q));
}

/** Validate manual queue input (digits, optional dots or hyphens, e.g. "3", "3.1", "2-1"). */
export function normalizeManualQueue(raw: string): string | null {
  const trimmed = raw.trim().replace(/,/g, '.');
  if (!trimmed || trimmed.length > 16) return null;
  if (!/^[0-9A-Za-zА-Яа-яІіЇїЄєҐґ._-]+$/.test(trimmed)) return null;
  return trimmed;
}
