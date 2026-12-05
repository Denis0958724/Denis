import type { Device, DeviceKind, Priority } from '@/domain/types';

import catalogData from './catalog.json';

export interface CatalogItem {
  id: string;
  brand: string;
  model: string;
  type: DeviceKind;
  capacityWh: number | null;
  inputW: number | null;
  outputW: number | null;
  leds: number | null;
}

export const catalog = (catalogData as { items: CatalogItem[] }).items;

export function catalogFor(kind: DeviceKind): CatalogItem[] {
  return catalog.filter((c) => c.type === kind);
}

/**
 * The name shown for a catalog model. Many official model names already start with the brand
 * ("Anker 325 Power Bank"), so the brand is added only when the model does not begin with it.
 */
export function catalogName(item: Pick<CatalogItem, 'brand' | 'model'>): string {
  const brand = item.brand.trim();
  const model = item.model.trim();
  if (!brand) return model;
  const head = model.slice(0, brand.length);
  const next = model.charAt(brand.length);
  if (head.toLowerCase() === brand.toLowerCase() && (next === '' || /[\s(]/.test(next))) return model;
  return `${brand} ${model}`;
}

interface KindDefaults {
  /** Typical battery capacity in Wh; null for devices without a battery. */
  capacityWh: number | null;
  chargeInputW: number;
  outputW?: number;
  drawW?: number;
  priority: Priority;
}

/**
 * Typical values used until the user enters the real ones. Deliberately round numbers;
 * the form tells the user they are typical, and personal estimates refine them later.
 */
export const KIND_DEFAULTS: Record<DeviceKind, KindDefaults> = {
  powerbank: { capacityWh: 37, chargeInputW: 18, outputW: 18, priority: 4 },
  power_station: { capacityWh: 256, chargeInputW: 300, outputW: 300, priority: 4 },
  laptop: { capacityWh: 50, chargeInputW: 65, drawW: 30, priority: 3 },
  smartphone: { capacityWh: 17, chargeInputW: 20, drawW: 2, priority: 1 },
  tablet: { capacityWh: 30, chargeInputW: 20, drawW: 5, priority: 3 },
  router: { capacityWh: null, chargeInputW: 0, drawW: 10, priority: 1 },
  ups: { capacityWh: 84, chargeInputW: 15, outputW: 360, priority: 4 },
  rechargeable_lamp: { capacityWh: 15, chargeInputW: 10, drawW: 3, priority: 2 },
  battery_12v: { capacityWh: 600, chargeInputW: 120, outputW: 300, priority: 4 },
  other: { capacityWh: 20, chargeInputW: 10, drawW: 5, priority: 4 },
};

/** Devices that store energy for others. */
export const STORAGE_KINDS: readonly DeviceKind[] = ['powerbank', 'power_station', 'ups', 'battery_12v'];

/** Devices that consume power while working, so "what it powers" makes sense for the other side. */
export function consumes(kind: DeviceKind): boolean {
  return KIND_DEFAULTS[kind].drawW !== undefined;
}

export function canPowerOthers(device: Pick<Device, 'kind' | 'capacityWh'>): boolean {
  return STORAGE_KINDS.includes(device.kind) && (device.capacityWh ?? 0) > 0;
}

/** Nominal Li-ion cell voltage used by power bank labels. */
export const NOMINAL_CELL_V = 3.7;

export function mahToWh(mah: number): number {
  return Math.round(((mah * NOMINAL_CELL_V) / 1000) * 10) / 10;
}

export function whToMah(wh: number): number {
  return Math.round((wh * 1000) / NOMINAL_CELL_V);
}
