import type { Device, LevelSource, ScheduleDay } from '../../domain/types';
import { buildTimeline } from '../timeline';
import { parseIso } from '../time';
import type { EnergySample } from './estimate';

/** Reading error of a level by where it came from. LED segments are coarse: 4 segments means steps of 25 %. */
export function levelErrorFor(source: LevelSource, via?: 'led' | 'display'): number {
  if (source === 'photo') return via === 'led' ? 0.12 : 0.03;
  if (source === 'manual') return 0.04;
  return 0.2;
}

/** Catalog draw of the device and of everything powered through it, in watts (what the planner assumed). */
export function subtreeDrawW(devices: readonly Device[], deviceId: string): number {
  const byParent = new Map<string, Device[]>();
  for (const d of devices) {
    if (d.poweredBy) byParent.set(d.poweredBy, [...(byParent.get(d.poweredBy) ?? []), d]);
  }
  const seen = new Set<string>();
  const walk = (id: string): number => {
    if (seen.has(id)) return 0;
    seen.add(id);
    const self = devices.find((d) => d.id === id);
    const own = self?.drawW ?? 0;
    return own + (byParent.get(id) ?? []).reduce((sum, child) => sum + walk(child.id), 0);
  };
  return walk(deviceId);
}

/**
 * True when the whole interval lies inside one planned outage, so no mains power was available
 * and any drop of the level came from the loads. A possible outage ("maybe") does not count.
 */
export function insidePlannedOutage(days: ScheduleDay[], fromAt: string, toAt: string): boolean {
  const from = parseIso(fromAt);
  const to = parseIso(toAt);
  const segments = buildTimeline(days, from, to);
  if (segments.length !== 1) return false;
  const [segment] = segments;
  return !segment.on && !segment.hasMaybe && segment.start <= from && segment.end >= to;
}

/**
 * A discharge sample from two readings of the same device, or null when the interval is not clean
 * (it reaches outside an outage, so charging may have happened in between).
 */
export function dischargeSampleFromReadings(args: {
  device: Device;
  devices: readonly Device[];
  days: ScheduleDay[];
  from: { level: number; at: string };
  to: { level: number; at: string };
  levelError?: number;
}): EnergySample | null {
  if (!insidePlannedOutage(args.days, args.from.at, args.to.at)) return null;
  const loadW = subtreeDrawW(args.devices, args.device.id);
  if (loadW <= 0) return null;
  return {
    deviceId: args.device.id,
    kind: 'discharge',
    fromAt: args.from.at,
    toAt: args.to.at,
    fromLevel: args.from.level,
    toLevel: args.to.level,
    loadW,
    levelError: args.levelError ?? levelErrorFor(args.device.levelSource),
  };
}

/** A charge sample from a charge that the user confirmed ("put on charge", "checked later"). */
export function chargeSampleFromReadings(args: {
  device: Device;
  from: { level: number; at: string };
  to: { level: number; at: string };
  inputW?: number;
  levelError?: number;
}): EnergySample {
  return {
    deviceId: args.device.id,
    kind: 'charge',
    fromAt: args.from.at,
    toAt: args.to.at,
    fromLevel: args.from.level,
    toLevel: args.to.level,
    inputW: args.inputW,
    levelError: args.levelError ?? levelErrorFor(args.device.levelSource),
  };
}
